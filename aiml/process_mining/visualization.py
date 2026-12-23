import argparse
import shutil
from pathlib import Path

import pandas as pd
import pm4py

from aiml.process_mining.discovery import (
    DEFAULT_OUTPUT,
    DEFAULT_SNAPSHOT,
    discover_transitions,
    load_event_log,
)


def build_dfg(events: pd.DataFrame):
    """Build DFGs using the validated case event ordering."""

    transitions = discover_transitions(events)

    frequency_dfg = {
        (row.activity, row.next_activity): int(row.frequency)
        for row in transitions.itertuples(index=False)
    }

    # PM4Py expects performance durations in seconds.
    performance_dfg = {
        (row.activity, row.next_activity): {
            "mean": float(row.mean_hours * 3600)
        }
        for row in transitions.itertuples(index=False)
    }

    grouped = events.groupby("case_id", sort=False)["activity"]

    start_activities = grouped.first().value_counts().to_dict()
    end_activities = grouped.last().value_counts().to_dict()

    return (
        frequency_dfg,
        performance_dfg,
        start_activities,
        end_activities,
    )


def save_frequency_graph(events, output_path, title):
    """Generate a frequency-based process map."""

    frequency, _, starts, ends = build_dfg(events)

    pm4py.save_vis_dfg(
        frequency,
        starts,
        ends,
        str(output_path),
        rankdir="LR",
        graph_title=title,
    )

    print(f"Generated: {output_path}")


def save_performance_graph(events, output_path):
    """Generate an elapsed-transition-time process map."""

    _, performance, starts, ends = build_dfg(events)

    pm4py.save_vis_performance_dfg(
        performance,
        starts,
        ends,
        str(output_path),
        aggregation_measure="mean",
        rankdir="LR",
        graph_title="Mean Elapsed Transition Time",
    )

    print(f"Generated: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ process visualization"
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

    if shutil.which("dot") is None:
        raise RuntimeError(
            "Graphviz is missing from PATH. Install it and run dot -V."
        )

    args.output.mkdir(parents=True, exist_ok=True)

    print("Loading curated event log...")
    events = load_event_log(args.snapshot)

    # 1. Full activity frequency graph
    save_frequency_graph(
        events,
        args.output / "frequency_dfg.svg",
        "Loan Workflow - Activity Frequency",
    )

    # 2. Full activity performance graph
    save_performance_graph(
        events,
        args.output / "performance_dfg.svg",
    )

    # 3. Application-level status progression
    application_events = events[
        events["activity"].str.startswith("A_")
    ].copy()

    save_frequency_graph(
        application_events,
        args.output / "application_dfg.svg",
        "Loan Application Status Progression",
    )

    # 4. Lifecycle-aware process graph
    lifecycle_events = events.copy()

    lifecycle_events["activity"] = (
        lifecycle_events["activity"]
        + " ["
        + lifecycle_events["lifecycle"].fillna("unknown")
        + "]"
    )

    save_frequency_graph(
        lifecycle_events,
        args.output / "lifecycle_dfg.svg",
        "Lifecycle-Aware Loan Workflow",
    )

    print("\nAll process visualizations generated.")


if __name__ == "__main__":
    main()