import argparse
import json
from pathlib import Path

import pandas as pd

DEFAULT_SNAPSHOT = Path("data/processed/curated-v1-batch-001")
DEFAULT_OUTPUT = Path("artifacts/reports/process_mining")


def load_event_log(snapshot: Path) -> pd.DataFrame:
    """Load the required columns from the validated event dataset."""

    events = pd.read_parquet(
        snapshot / "clean_events.parquet",
        columns=[
            "case_id",
            "activity",
            "timestamp",
            "event_index",
            "lifecycle",
        ],
    )

    if events.empty:
        raise ValueError("Event log is empty.")

    if events.duplicated(["case_id", "event_index"]).any():
        raise ValueError("Duplicate case positions detected.")

    return events.sort_values(
        ["case_id", "event_index"]
    ).reset_index(drop=True)


def activity_analysis(events: pd.DataFrame) -> pd.DataFrame:
    """Calculate activity frequency and affected applications."""

    return (
        events.groupby("activity")
        .agg(
            event_count=("activity", "size"),
            case_count=("case_id", "nunique"),
        )
        .sort_values("event_count", ascending=False)
        .reset_index()
    )


def discover_variants(events: pd.DataFrame) -> pd.DataFrame:
    """Identify distinct ordered activity sequences."""

    traces = events.groupby("case_id", sort=False)["activity"].agg(tuple)

    variants = (
        traces.value_counts()
        .rename_axis("variant")
        .reset_index(name="case_count")
    )

    variants["percentage"] = (
        variants["case_count"] / len(traces) * 100
    )

    variants["activity_count"] = variants["variant"].map(len)
    variants["variant"] = variants["variant"].map(" → ".join)

    return variants


def discover_transitions(events: pd.DataFrame) -> pd.DataFrame:
    """Calculate directly-following activities and elapsed-time statistics."""

    transitions = events.copy()

    grouped = transitions.groupby("case_id", sort=False)

    transitions["next_activity"] = grouped["activity"].shift(-1)
    transitions["next_timestamp"] = grouped["timestamp"].shift(-1)

    transitions = transitions.dropna(subset=["next_activity"]).copy()

    transitions["elapsed_hours"] = (
        transitions["next_timestamp"] - transitions["timestamp"]
    ).dt.total_seconds() / 3600

    if transitions["elapsed_hours"].lt(0).any():
        raise ValueError("Negative transition durations detected.")

    return (
        transitions.groupby(["activity", "next_activity"])
        .agg(
            frequency=("case_id", "size"),
            case_count=("case_id", "nunique"),
            mean_hours=("elapsed_hours", "mean"),
            median_hours=("elapsed_hours", "median"),
            p90_hours=("elapsed_hours", lambda x: x.quantile(0.90)),
            max_hours=("elapsed_hours", "max"),
        )
        .sort_values("frequency", ascending=False)
        .reset_index()
    )


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ initial process discovery"
    )

    parser.add_argument(
        "--snapshot",
        type=Path,
        default=DEFAULT_SNAPSHOT,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
    )

    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    print("Loading curated event log...")
    events = load_event_log(args.snapshot)

    print("Analyzing activities...")
    activities = activity_analysis(events)

    print("Discovering process variants...")
    variants = discover_variants(events)

    print("Discovering activity transitions...")
    transitions = discover_transitions(events)

    case_count = events["case_id"].nunique()

    summary = {
        "snapshot": str(args.snapshot),
        "total_events": len(events),
        "total_cases": case_count,
        "unique_activities": events["activity"].nunique(),
        "unique_lifecycle_transitions": events["lifecycle"].nunique(),
        "unique_variants": len(variants),
        "unique_transitions": len(transitions),
        "total_transitions": int(transitions["frequency"].sum()),
        "average_events_per_case": round(len(events) / case_count, 2),
    }

    # Every trace containing N events must have N-1 transitions.
    if summary["total_transitions"] != len(events) - case_count:
        raise ValueError("Transition counts do not reconcile.")

    activities.to_csv(args.output / "activity_statistics.csv", index=False)
    variants.to_csv(args.output / "process_variants.csv", index=False)
    transitions.to_csv(args.output / "transition_statistics.csv", index=False)

    (args.output / "discovery_summary.json").write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print("\n========== PROCESS DISCOVERY SUMMARY ==========")
    print(json.dumps(summary, indent=2))

    print("\n========== TOP 10 ACTIVITIES ==========")
    print(activities.head(10).to_string(index=False))

    print("\n========== TOP 10 TRANSITIONS ==========")
    print(transitions.head(10).to_string(index=False))

    print(f"\nReports saved to: {args.output}")


if __name__ == "__main__":
    main()
