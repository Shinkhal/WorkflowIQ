import argparse
import json
from pathlib import Path

import pandas as pd
import pm4py

from aiml.process_mining.discovery import (
    DEFAULT_OUTPUT,
    DEFAULT_SNAPSHOT,
)
from aiml.process_mining.provenance import verify_model_provenance
from aiml.process_mining.structured_discovery import (
    build_application_log,
    split_cases,
)


def evaluate_conformance(log, net, initial_marking, final_marking):
    """Replay held-out traces against the saved Petri net."""

    diagnostics = pm4py.conformance_diagnostics_token_based_replay(
        log,
        net,
        initial_marking,
        final_marking,
        return_diagnostics_dataframe=False,
        opt_parameters={
            "consider_remaining_in_fitness": True,
            # PM4Py can share unknown-activity state across replay variants.
            # Check unknown labels independently per trace below.
            "consider_activities_not_in_model_in_fitness": False,
        },
    )

    if len(diagnostics) != len(log):
        raise ValueError("Replay result count does not match case count.")

    visible_activities = {
        t.label for t in net.transitions
        if t.label is not None
    }

    rows = []

    for trace, result in zip(log, diagnostics, strict=True):

        activities = [
            event["concept:name"] for event in trace
        ]

        unknown_activities = sorted(
            set(activities) - visible_activities
        )

        problem_activities = sorted({
            transition.label
            for transition in result.get("transitions_with_problems", [])
            if transition.label is not None
        })

        missing = int(result["missing_tokens"])
        remaining = int(result["remaining_tokens"])

        is_fit = (
            bool(result["trace_is_fit"])
            and missing == 0
            and remaining == 0
            and not unknown_activities
        )

        rows.append({
            "case_id": trace.attributes["concept:name"],
            "is_fit": is_fit,
            "trace_fitness": float(result["trace_fitness"]),
            "missing_tokens": missing,
            "remaining_tokens": remaining,
            "consumed_tokens": int(result["consumed_tokens"]),
            "produced_tokens": int(result["produced_tokens"]),
            "event_count": len(trace),
            "terminal_activity": activities[-1],
            "contains_a_complete": "A_Complete" in activities,
            "unknown_activities": " | ".join(unknown_activities),
            "problem_activities": " | ".join(problem_activities),
            "variant": " → ".join(activities),
        })

    return pd.DataFrame(rows)


def summarize_conformance(results: pd.DataFrame):
    """Calculate aggregate token replay metrics."""

    missing = int(results["missing_tokens"].sum())
    remaining = int(results["remaining_tokens"].sum())
    consumed = int(results["consumed_tokens"].sum())
    produced = int(results["produced_tokens"].sum())

    if consumed == 0 or produced == 0:
        raise ValueError("Invalid token replay denominators.")

    log_fitness = (
        0.5 * (1 - missing / consumed)
        + 0.5 * (1 - remaining / produced)
    )

    fitting_cases = int(results["is_fit"].sum())

    return {
        "evaluated_cases": len(results),
        "fitting_cases": fitting_cases,
        "non_fitting_cases": len(results) - fitting_cases,
        "fitting_cases_pct": fitting_cases / len(results) * 100,
        "average_trace_fitness": float(
            results["trace_fitness"].mean()
        ),
        "log_fitness": float(log_fitness),
        "total_missing_tokens": missing,
        "total_remaining_tokens": remaining,
        "total_consumed_tokens": consumed,
        "total_produced_tokens": produced,
        "cases_without_a_complete": int(
            (~results["contains_a_complete"]).sum()
        ),
    }


def analyze_deviation_patterns(results: pd.DataFrame):
    """Group non-fitting cases by their observed variants."""

    deviations = results[~results["is_fit"]]

    return (
        deviations.groupby(
            ["terminal_activity", "variant"],
            dropna=False,
        )
        .agg(
            case_count=("case_id", "size"),
            mean_fitness=("trace_fitness", "mean"),
            missing_tokens=("missing_tokens", "sum"),
            remaining_tokens=("remaining_tokens", "sum"),
        )
        .reset_index()
        .sort_values("case_count", ascending=False)
    )


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ held-out conformance evaluation"
    )

    parser.add_argument(
        "--snapshot",
        type=Path,
        default=DEFAULT_SNAPSHOT,
    )

    parser.add_argument(
        "--model-dir",
        type=Path,
        default=DEFAULT_OUTPUT / "models",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT / "conformance",
    )

    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    metadata = json.loads(
        (args.model_dir / "model_summary.json").read_text(
            encoding="utf-8"
        )
    )

    print("Reconstructing original chronological split...")

    train_ids, test_ids, split_metadata = split_cases(
        args.snapshot,
        cutoff=metadata["cutoff_utc"],
    )

    if (
        len(train_ids) != metadata["training_cases"]
        or len(test_ids) != metadata["test_cases"]
        or train_ids & test_ids
    ):
        raise ValueError("Case split differs from model metadata.")

    verify_model_provenance(
        args.snapshot, args.model_dir, metadata, train_ids, test_ids
    )

    print("Loading saved Petri net...")

    net, initial_marking, final_marking = pm4py.read_pnml(
        str(args.model_dir / "application_petri_net.pnml")
    )

    print(f"Building held-out log with {len(test_ids):,} cases...")

    test_log = build_application_log(
        args.snapshot,
        test_ids,
    )

    print("Executing token-based replay...")

    results = evaluate_conformance(
        test_log,
        net,
        initial_marking,
        final_marking,
    )

    print("Calculating fitness metrics...")

    summary = summarize_conformance(results)

    print("Calculating model precision...")

    summary["precision"] = float(
        pm4py.precision_token_based_replay(
            test_log,
            net,
            initial_marking,
            final_marking,
        )
    )

    summary["evaluation_split"] = "chronological_test"
    summary["cutoff_utc"] = split_metadata["cutoff_utc"]
    summary["activity_projection"] = "A_*"

    deviations = analyze_deviation_patterns(results)

    outcome_summary = (
        results.groupby("terminal_activity")
        .agg(
            total_cases=("case_id", "size"),
            fitting_cases=("is_fit", "sum"),
            average_fitness=("trace_fitness", "mean"),
        )
        .reset_index()
    )

    outcome_summary["fitting_rate_pct"] = (
        outcome_summary["fitting_cases"]
        / outcome_summary["total_cases"]
        * 100
    )

    # Recheck immutable inputs before writing the evaluation reports.
    verify_model_provenance(
        args.snapshot, args.model_dir, metadata, train_ids, test_ids
    )

    results.to_csv(
        args.output / "case_conformance.csv",
        index=False,
    )

    deviations.to_csv(
        args.output / "deviation_patterns.csv",
        index=False,
    )

    outcome_summary.to_csv(
        args.output / "conformance_by_outcome.csv",
        index=False,
    )

    (args.output / "conformance_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print("\n========== CONFORMANCE SUMMARY ==========")
    print(json.dumps(summary, indent=2))

    print("\n========== CONFORMANCE BY OUTCOME ==========")
    print(outcome_summary.round(4).to_string(index=False))

    print("\n========== TOP DEVIATION PATTERNS ==========")
    print(deviations.head(10).to_string(index=False))

    print(f"\nReports saved to: {args.output}")


if __name__ == "__main__":
    main()
