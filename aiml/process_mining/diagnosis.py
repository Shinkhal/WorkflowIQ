import argparse

import pandas as pd

from aiml.process_mining.discovery import (
    DEFAULT_OUTPUT,
    DEFAULT_SNAPSHOT,
    discover_transitions,
    load_event_log,
)


def detect_bottlenecks(
    events: pd.DataFrame,
    min_cases: int = 100,
) -> pd.DataFrame:
    """Identify high-delay transition candidates."""

    transitions = discover_transitions(events)

    # Exclude rare transitions from the primary ranking.
    candidates = transitions[
        transitions["case_count"] >= min_cases
    ].copy()

    # Estimated aggregate elapsed transition exposure.
    candidates["aggregate_elapsed_hours"] = (
        candidates["frequency"] * candidates["mean_hours"]
    )

    candidates["median_delay_rank"] = (
        candidates["median_hours"]
        .rank(method="min", ascending=False)
        .astype(int)
    )

    candidates["p90_delay_rank"] = (
        candidates["p90_hours"]
        .rank(method="min", ascending=False)
        .astype(int)
    )

    return candidates.sort_values(
        ["p90_hours", "median_hours"],
        ascending=False,
    )


def repeat_statistics(events: pd.DataFrame) -> pd.DataFrame:
    """Calculate repeated activity occurrences across applications."""

    counts = (
        events.groupby(["case_id", "activity"])
        .size()
        .reset_index(name="occurrences")
    )

    counts["is_repeat"] = counts["occurrences"] > 1

    counts["extra_occurrences"] = (
        counts["occurrences"] - 1
    ).clip(lower=0)

    report = (
        counts.groupby("activity")
        .agg(
            affected_cases=("case_id", "size"),
            total_occurrences=("occurrences", "sum"),
            repeated_cases=("is_repeat", "sum"),
            extra_occurrences=("extra_occurrences", "sum"),
            max_occurrences=("occurrences", "max"),
        )
        .reset_index()
    )

    report["repeat_rate_pct"] = (
        report["repeated_cases"]
        / report["affected_cases"]
        * 100
    )

    return report.sort_values(
        "extra_occurrences",
        ascending=False,
    )


def analyze_application_repeats(events: pd.DataFrame) -> pd.DataFrame:
    """Identify repeated application state changes."""

    application_events = events[
        events["activity"].str.startswith("A_")
    ]

    return repeat_statistics(application_events)


def analyze_work_repeats(events: pd.DataFrame) -> pd.DataFrame:
    """Identify repeated scheduling of the same workflow activity."""

    work_events = events[
        events["activity"].str.startswith("W_")
        & events["lifecycle"].str.lower().eq("schedule")
    ]

    # Start, suspend and resume records are deliberately excluded.
    return repeat_statistics(work_events)


def analyze_lifecycle(events: pd.DataFrame) -> pd.DataFrame:
    """Calculate activity-by-lifecycle occurrence statistics."""

    return (
        events.groupby(
            ["activity", "lifecycle"],
            dropna=False,
        )
        .agg(
            event_count=("case_id", "size"),
            case_count=("case_id", "nunique"),
        )
        .reset_index()
        .sort_values("event_count", ascending=False)
    )


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ process diagnosis"
    )

    parser.add_argument(
        "--snapshot",
        type=type(DEFAULT_SNAPSHOT),
        default=DEFAULT_SNAPSHOT,
    )

    parser.add_argument(
        "--output",
        type=type(DEFAULT_OUTPUT),
        default=DEFAULT_OUTPUT,
    )

    parser.add_argument("--min-cases", type=int, default=100)

    args = parser.parse_args()

    if args.min_cases < 1:
        parser.error("--min-cases must be positive")

    args.output.mkdir(parents=True, exist_ok=True)

    print("Loading event log...")
    events = load_event_log(args.snapshot)

    print("Analyzing bottleneck candidates...")
    bottlenecks = detect_bottlenecks(events, args.min_cases)

    print("Analyzing repeated application states...")
    application_repeats = analyze_application_repeats(events)

    print("Analyzing repeated workflow schedules...")
    work_repeats = analyze_work_repeats(events)

    print("Analyzing lifecycle transitions...")
    lifecycle = analyze_lifecycle(events)

    reports = {
        "bottleneck_candidates.csv": bottlenecks,
        "application_repeats.csv": application_repeats,
        "work_schedule_repeats.csv": work_repeats,
        "lifecycle_statistics.csv": lifecycle,
    }

    for filename, report in reports.items():
        report.to_csv(args.output / filename, index=False)

    print("\n========== BOTTLENECK CANDIDATES ==========")

    print(
        bottlenecks[
            [
                "activity",
                "next_activity",
                "case_count",
                "median_hours",
                "p90_hours",
            ]
        ].head(10).to_string(index=False)
    )

    print("\n========== APPLICATION REPEATS ==========")
    print(application_repeats.head(10).to_string(index=False))

    print("\n========== WORK SCHEDULE REPEATS ==========")
    print(work_repeats.head(10).to_string(index=False))

    print(f"\nDiagnostic reports saved to: {args.output}")


if __name__ == "__main__":
    main()