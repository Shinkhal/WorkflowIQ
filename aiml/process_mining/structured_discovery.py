import argparse
import json
from pathlib import Path

import pandas as pd
import pm4py
from pm4py.objects.log.obj import Event, EventLog, Trace

from aiml.process_mining.discovery import (
    DEFAULT_OUTPUT,
    DEFAULT_SNAPSHOT,
)
from aiml.process_mining.manifest import snapshot_manifest
from aiml.process_mining.provenance import build_model_provenance

TERMINAL_STATUSES = {"pending", "denied", "cancelled"}


def split_cases(snapshot: Path, cutoff=None):
    """Create a chronological split without crossing case boundaries."""

    cases = pd.read_parquet(
        snapshot / "case_summary.parquet",
        columns=[
            "case_id",
            "case_status",
            "start_timestamp",
            "terminal_timestamp",
        ],
    )

    valid = cases[
        cases["case_status"].isin(TERMINAL_STATUSES | {"open"})
    ].dropna(subset=["start_timestamp"])

    valid = valid.sort_values(
        ["start_timestamp", "case_id"]
    ).reset_index(drop=True)

    if valid.empty:
        raise ValueError("No valid applications available.")

    if cutoff is None:
        cutoff = valid.iloc[int(len(valid) * 0.70)]["start_timestamp"]
    else:
        cutoff = pd.Timestamp(cutoff)

    completed = valid[
        valid["case_status"].isin(TERMINAL_STATUSES)
    ].dropna(subset=["terminal_timestamp"])

    train = completed[
        (completed["start_timestamp"] < cutoff)
        & (completed["terminal_timestamp"] < cutoff)
    ]

    test = completed[
        completed["start_timestamp"] >= cutoff
    ]

    crossing = completed[
        (completed["start_timestamp"] < cutoff)
        & (completed["terminal_timestamp"] >= cutoff)
    ]

    train_ids = set(train["case_id"])
    test_ids = set(test["case_id"])

    if train_ids & test_ids:
        raise ValueError("Training and test cases overlap.")

    if not train_ids or not test_ids:
        raise ValueError("Training or test split is empty.")

    metadata = {
        "cutoff_utc": cutoff.isoformat(),
        "eligible_completed_cases": len(completed),
        "training_cases": len(train_ids),
        "test_cases": len(test_ids),
        "excluded_crossing_cases": len(crossing),
        "excluded_open_cases": int(
            valid["case_status"].eq("open").sum()
        ),
    }

    if len(train_ids) + len(test_ids) + len(crossing) != len(completed):
        raise ValueError("Case split does not reconcile.")

    return train_ids, test_ids, metadata


def build_application_log(snapshot: Path, case_ids: set):
    """Construct ordered PM4Py traces for application states."""

    events = pd.read_parquet(
        snapshot / "prediction_events.parquet",
        columns=["case_id", "activity", "timestamp", "event_index"],
    )

    events = events[
        events["case_id"].isin(case_ids)
        & events["activity"].str.startswith("A_")
    ].sort_values(["case_id", "event_index"])

    if events.duplicated(["case_id", "event_index"]).any():
        raise ValueError("Duplicate event positions.")

    log = EventLog()

    for case_id, group in events.groupby("case_id", sort=False):

        trace = Trace(
            attributes={"concept:name": str(case_id)}
        )

        for row in group.itertuples(index=False):
            trace.append(Event({
                "concept:name": row.activity,
                "time:timestamp": row.timestamp.to_pydatetime(),
            }))

        log.append(trace)

    if len(log) != len(case_ids):
        raise ValueError("Some selected cases have no application trace.")

    return log


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ structured process discovery"
    )

    parser.add_argument(
        "--snapshot",
        type=Path,
        default=DEFAULT_SNAPSHOT,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT / "models",
    )

    parser.add_argument(
        "--noise-threshold",
        type=float,
        default=0.1,
    )

    args = parser.parse_args()

    if not 0 <= args.noise_threshold < 1:
        parser.error("Noise threshold must be in [0, 1).")

    args.output.mkdir(parents=True, exist_ok=True)

    print("Creating chronological case split...")

    inputs = snapshot_manifest(args.snapshot)
    train_ids, test_ids, metadata = split_cases(args.snapshot)

    print(json.dumps(metadata, indent=2))

    print("\nBuilding historical application event log...")

    train_log = build_application_log(
        args.snapshot,
        train_ids,
    )

    print("Discovering process tree using Inductive Miner...")

    tree = pm4py.discover_process_tree_inductive(
        train_log,
        noise_threshold=args.noise_threshold,
        multi_processing=False,
    )

    print("Converting process tree to Petri net...")

    net, initial_marking, final_marking = (
        pm4py.convert_to_petri_net(tree)
    )

    print("Converting process tree to BPMN...")

    bpmn = pm4py.convert_to_bpmn(tree)

    print("Exporting process models...")

    pm4py.write_ptml(
        tree,
        str(args.output / "application_process_tree.ptml"),
    )

    pm4py.write_pnml(
        net,
        initial_marking,
        final_marking,
        str(args.output / "application_petri_net.pnml"),
    )

    pm4py.write_bpmn(
        bpmn,
        str(args.output / "application_process.bpmn"),
    )

    print("Generating visualizations...")

    pm4py.save_vis_process_tree(
        tree,
        str(args.output / "application_process_tree.svg"),
    )

    pm4py.save_vis_petri_net(
        net,
        initial_marking,
        final_marking,
        str(args.output / "application_petri_net.svg"),
    )

    pm4py.save_vis_bpmn(
        bpmn,
        str(args.output / "application_bpmn.svg"),
    )

    metadata.update({
        "snapshot": str(args.snapshot),
        "algorithm": "Inductive Miner",
        "activity_projection": "A_*",
        "noise_threshold": args.noise_threshold,
        "training_events": sum(len(trace) for trace in train_log),
        "petri_net_places": len(net.places),
        "petri_net_transitions": len(net.transitions),
        "petri_net_arcs": len(net.arcs),
        "visible_transitions": sum(
            t.label is not None for t in net.transitions
        ),
        "silent_transitions": sum(
            t.label is None for t in net.transitions
        ),
    })

    metadata["model_provenance"] = build_model_provenance(
        args.snapshot, args.output, inputs, train_ids, test_ids
    )

    (args.output / "model_summary.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8",
    )

    print("\n========== DISCOVERED PROCESS TREE ==========")
    print(tree)

    print("\n========== MODEL SUMMARY ==========")
    print(json.dumps(metadata, indent=2))

    print(f"\nModels saved to: {args.output}")


if __name__ == "__main__":
    main()
