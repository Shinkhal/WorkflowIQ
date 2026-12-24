import argparse
from pathlib import Path

import pandas as pd

from aiml.process_mining.discovery import (
    DEFAULT_OUTPUT,
    DEFAULT_SNAPSHOT,
)


def load_resource_events(snapshot: Path) -> pd.DataFrame:
    """Load observed resource assignments and event history."""

    events = pd.read_parquet(
        snapshot / "clean_events.parquet",
        columns=[
            "case_id",
            "event_index",
            "activity",
            "lifecycle",
            "timestamp",
            "resource_id",
        ],
    )

    if events.duplicated(["case_id", "event_index"]).any():
        raise ValueError("Duplicate event positions detected.")

    return events.sort_values(
        ["case_id", "event_index"]
    ).reset_index(drop=True)


def analyze_resource_workload(events: pd.DataFrame) -> pd.DataFrame:
    """Calculate recorded event workload per pseudonymous resource."""

    assigned = events.dropna(subset=["resource_id"])

    return (
        assigned.groupby("resource_id")
        .agg(
            event_count=("activity", "size"),
            unique_cases=("case_id", "nunique"),
            unique_activities=("activity", "nunique"),
            first_observed=("timestamp", "min"),
            last_observed=("timestamp", "max"),
        )
        .reset_index()
        .sort_values("event_count", ascending=False)
    )


def analyze_activity_resources(events: pd.DataFrame) -> pd.DataFrame:
    """Calculate resource coverage for each activity."""

    return (
        events.groupby("activity")
        .agg(
            event_count=("activity", "size"),
            assigned_events=("resource_id", "count"),
            unique_resources=("resource_id", "nunique"),
            unique_cases=("case_id", "nunique"),
        )
        .reset_index()
        .sort_values("event_count", ascending=False)
    )


def analyze_handoffs(events: pd.DataFrame) -> pd.DataFrame:
    """Analyze resource changes between adjacent recorded events."""

    transitions = events.copy()

    grouped = transitions.groupby("case_id", sort=False)

    transitions["next_resource"] = grouped["resource_id"].shift(-1)
    transitions["next_activity"] = grouped["activity"].shift(-1)
    transitions["next_timestamp"] = grouped["timestamp"].shift(-1)

    # Only compare adjacent events with known resource assignments.
    transitions = transitions.dropna(
        subset=["resource_id", "next_resource", "next_activity"]
    ).copy()

    transitions["is_handoff"] = (
        transitions["resource_id"] != transitions["next_resource"]
    )

    transitions["elapsed_hours"] = (
        transitions["next_timestamp"] - transitions["timestamp"]
    ).dt.total_seconds() / 3600

    if transitions["elapsed_hours"].lt(0).any():
        raise ValueError("Negative transition duration detected.")

    transitions["handoff_case_id"] = transitions["case_id"].where(transitions["is_handoff"])

    report = (
        transitions.groupby(["activity", "next_activity"])
        .agg(
            comparable_transitions=("case_id", "size"),
            handoff_count=("is_handoff", "sum"),
            comparable_cases=("case_id", "nunique"),
            handoff_cases=("handoff_case_id", "nunique"),
        )
        .reset_index()
    )

    report["handoff_rate_pct"] = (
        report["handoff_count"]
        / report["comparable_transitions"]
        * 100
    )

    return report.sort_values("handoff_count", ascending=False)


def analyze_handoff_duration(
    events: pd.DataFrame,
) -> pd.DataFrame:
    """Compare elapsed durations with and without resource changes."""

    transitions = events.copy()

    grouped = transitions.groupby("case_id", sort=False)

    transitions["next_resource"] = grouped["resource_id"].shift(-1)
    transitions["next_activity"] = grouped["activity"].shift(-1)
    transitions["next_timestamp"] = grouped["timestamp"].shift(-1)

    transitions = transitions.dropna(
        subset=["resource_id", "next_resource", "next_activity"]
    ).copy()

    transitions["is_handoff"] = (
        transitions["resource_id"] != transitions["next_resource"]
    )

    transitions["elapsed_hours"] = (
        transitions["next_timestamp"] - transitions["timestamp"]
    ).dt.total_seconds() / 3600

    if transitions["elapsed_hours"].lt(0).any():
        raise ValueError("Negative transition duration detected.")

    return (
        transitions.groupby(
            ["activity", "next_activity", "is_handoff"]
        )
        .agg(
            transition_count=("case_id", "size"),
            mean_elapsed_hours=("elapsed_hours", "mean"),
            median_elapsed_hours=("elapsed_hours", "median"),
            p90_elapsed_hours=(
                "elapsed_hours",
                lambda values: values.quantile(0.90),
            ),
        )
        .reset_index()
    )


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ resource analytics"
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

    print("Loading resource event records...")
    events = load_resource_events(args.snapshot)

    print("Analyzing resource workloads...")
    workload = analyze_resource_workload(events)

    print("Analyzing activity-resource distribution...")
    activity_resources = analyze_activity_resources(events)

    print("Analyzing handoff frequencies...")
    handoffs = analyze_handoffs(events)

    print("Analyzing handoff durations...")
    durations = analyze_handoff_duration(events)

    reports = {
        "resource_workload.csv": workload,
        "activity_resources.csv": activity_resources,
        "resource_handoffs.csv": handoffs,
        "handoff_durations.csv": durations,
    }

    for filename, report in reports.items():
        report.to_csv(args.output / filename, index=False)

    print("\n========== RESOURCE SUMMARY ==========")
    print(f"Total events: {len(events):,}")
    print(f"Observed resources: {events['resource_id'].nunique():,}")
    print(f"Missing resource assignments: {events['resource_id'].isna().sum():,}")

    print("\n========== ACTIVITY RESOURCE DISTRIBUTION ==========")
    print(activity_resources.head(10).to_string(index=False))

    print("\n========== TOP RESOURCE HANDOFFS ==========")
    print(handoffs.head(10).round(2).to_string(index=False))

    print(f"\nResource reports saved to: {args.output}")


if __name__ == "__main__":
    main()
