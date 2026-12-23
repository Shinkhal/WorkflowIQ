import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from aiml.process_mining.discovery import (
    DEFAULT_OUTPUT,
    DEFAULT_SNAPSHOT,
)

TERMINAL_STATUSES = {"pending", "denied", "cancelled"}


def build_case_features(snapshot: Path) -> pd.DataFrame:
    """Generate retrospective pre-decision activity counts."""

    events = pd.read_parquet(
        snapshot / "prediction_events.parquet",
        columns=["case_id", "activity", "lifecycle"],
    )

    cases = pd.read_parquet(
        snapshot / "case_summary.parquet",
        columns=["case_id", "case_status", "tat_hours"],
    )

    # Ambiguous cases cannot support reliable outcome comparisons.
    cases = cases[cases["case_status"] != "ambiguous"].copy()

    features = pd.DataFrame({
        "case_id": events["case_id"],
        "incomplete_count": events["activity"].eq("A_Incomplete"),
        "validation_count": events["activity"].eq("A_Validating"),

        "validation_schedule_count": (
            events["activity"].eq("W_Validate application")
            & events["lifecycle"].eq("schedule")
        ),

        "offer_call_schedule_count": (
            events["activity"].eq("W_Call after offers")
            & events["lifecycle"].eq("schedule")
        ),
    })

    features = features.groupby("case_id").sum().reset_index()

    result = cases.merge(
        features,
        on="case_id",
        how="left",
        validate="one_to_one",
        indicator=True,
    )

    if result["_merge"].ne("both").any():
        raise ValueError("Missing observed event history for a case.")

    result = result.drop(columns="_merge")

    result["is_completed"] = (
        result["case_status"].isin(TERMINAL_STATUSES)
    )

    return result


def create_cohorts(
    cases: pd.DataFrame,
    feature: str,
) -> pd.DataFrame:
    """Group applications by observed activity count."""

    result = cases.copy()

    result["cohort"] = np.select(
        [
            result[feature].eq(0),
            result[feature].eq(1),
        ],
        ["0", "1"],
        default="2+",
    )

    result["cohort"] = pd.Categorical(
        result["cohort"],
        categories=["0", "1", "2+"],
        ordered=True,
    )

    return result


def compare_cohorts(
    cases: pd.DataFrame,
    feature: str,
) -> pd.DataFrame:
    """Compare outcomes and completed-case TAT across cohorts."""

    cohorts = create_cohorts(cases, feature)
    rows = []

    for cohort, group in cohorts.groupby("cohort", observed=True):

        completed = group[group["is_completed"]]
        durations = completed["tat_hours"].dropna()

        cancelled = completed["case_status"].eq("cancelled").sum()
        denied = completed["case_status"].eq("denied").sum()
        pending = completed["case_status"].eq("pending").sum()

        rows.append({
            "feature": feature,
            "cohort": cohort,
            "total_cases": len(group),
            "completed_cases": len(completed),
            "open_cases": len(group) - len(completed),
            "tat_observations": len(durations),

            "mean_tat_days": durations.mean() / 24,
            "median_tat_days": durations.median() / 24,
            "p90_tat_days": durations.quantile(0.90) / 24,

            "cancelled_cases": cancelled,
            "denied_cases": denied,
            "pending_cases": pending,

            "cancellation_rate_pct": (
                cancelled / len(completed) * 100
                if len(completed)
                else np.nan
            ),
        })

    return pd.DataFrame(rows)


def compare_by_outcome(
    cases: pd.DataFrame,
    feature: str,
) -> pd.DataFrame:
    """Compare durations within identical decision outcome groups."""

    completed = cases[cases["is_completed"]]

    cohorts = create_cohorts(completed, feature)

    report = (
        cohorts.groupby(
            ["cohort", "case_status"],
            observed=True,
        )
        .agg(
            case_count=("case_id", "size"),
            mean_tat_hours=("tat_hours", "mean"),
            median_tat_hours=("tat_hours", "median"),
            p90_tat_hours=("tat_hours", lambda x: x.quantile(0.90)),
        )
        .reset_index()
    )

    report.insert(0, "feature", feature)

    return report


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ operational impact analysis"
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

    print("Building case-level activity features...")
    cases = build_case_features(args.snapshot)

    features = [
        "incomplete_count",
        "validation_count",
        "validation_schedule_count",
        "offer_call_schedule_count",
    ]

    cohort_reports = []
    outcome_reports = []

    for feature in features:
        print(f"\n========== {feature.upper()} ==========")

        report = compare_cohorts(cases, feature)
        cohort_reports.append(report)

        print(
            report[
                [
                    "cohort",
                    "total_cases",
                    "completed_cases",
                    "median_tat_days",
                    "p90_tat_days",
                    "cancellation_rate_pct",
                ]
            ].round(2).to_string(index=False)
        )

        outcome_reports.append(
            compare_by_outcome(cases, feature)
        )

    pd.concat(
        cohort_reports,
        ignore_index=True,
    ).to_csv(
        args.output / "operational_impact.csv",
        index=False,
    )

    pd.concat(
        outcome_reports,
        ignore_index=True,
    ).to_csv(
        args.output / "impact_by_outcome.csv",
        index=False,
    )

    print(f"\nTotal eligible cases: {len(cases):,}")
    print(f"Impact reports saved to: {args.output}")


if __name__ == "__main__":
    main()