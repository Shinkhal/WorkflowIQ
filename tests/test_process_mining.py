"""Synthetic regressions for WorkflowIQ's process mining modules."""
import sys
from datetime import UTC, datetime, timedelta
from xml.etree import ElementTree

import pandas as pd
import pm4py
import pytest
from pm4py.objects.log.obj import Event, EventLog, Trace

from aiml.process_mining import (
    conformance,
    diagnosis,
    discovery,
    impact_analysis,
    resource_analysis,
    structured_discovery,
    visualization,
)


@pytest.fixture
def events():
    # Two cases share A -> B, but only one changes known resource.
    records = [
        ("c1", 0, "A_Create Application", "complete", 0, "r1"),
        ("c1", 1, "A_Complete", "complete", 2, "r2"),
        ("c1", 2, "W_Validate application", "schedule", 3, "r2"),
        ("c1", 3, "W_Validate application", "start", 4, None),
        ("c1", 4, "W_Validate application", "resume", 5, "r1"),
        ("c1", 5, "W_Validate application", "schedule", 6, "r1"),
        ("c1", 6, "A_Validating", "complete", 7, "r1"),
        ("c1", 7, "A_Incomplete", "complete", 8, "r1"),
        ("c1", 8, "A_Validating", "complete", 9, "r1"),
        ("c1", 9, "A_Pending", "complete", 10, "r1"),
        ("c2", 0, "A_Create Application", "complete", 24, "r1"),
        ("c2", 1, "A_Complete", "complete", 28, "r1"),
        ("c2", 2, "A_Cancelled", "complete", 29, "r1"),
    ]
    frame = pd.DataFrame(
        records,
        columns=["case_id", "event_index", "activity", "lifecycle", "hour", "resource_id"],
    )
    frame["timestamp"] = pd.Timestamp("2016-01-01", tz="UTC") + pd.to_timedelta(
        frame.pop("hour"), unit="h"
    )
    return frame


def test_load_sorts_and_rejects_duplicate_positions(tmp_path, events):
    path = tmp_path / "clean_events.parquet"
    events.iloc[::-1].to_parquet(path, index=False)
    loaded = discovery.load_event_log(tmp_path)
    assert loaded["event_index"].tolist() == events["event_index"].tolist()
    assert loaded["case_id"].tolist() == events["case_id"].tolist()
    pd.concat([events, events.iloc[:1]]).to_parquet(path, index=False)
    with pytest.raises(ValueError, match="Duplicate"):
        discovery.load_event_log(tmp_path)
    with pytest.raises(ValueError, match="Duplicate"):
        resource_analysis.load_resource_events(tmp_path)


def test_activity_variants_and_transition_counts(events):
    activity = discovery.activity_analysis(events).set_index("activity")
    assert activity.loc["A_Complete", "event_count"] == 2
    assert activity.loc["W_Validate application", "case_count"] == 1
    variants = discovery.discover_variants(events)
    assert variants["case_count"].sum() == 2
    assert variants["percentage"].sum() == pytest.approx(100)
    assert set(variants["activity_count"]) == {3, 10}
    transitions = discovery.discover_transitions(events).set_index(["activity", "next_activity"])
    assert transitions["frequency"].sum() == len(events) - 2
    assert ("A_Pending", "A_Create Application") not in transitions.index
    edge = ("A_Create Application", "A_Complete")
    assert transitions.at[edge, "frequency"] == 2
    assert transitions.at[edge, "case_count"] == 2
    assert transitions.at[edge, "median_hours"] == pytest.approx(3)
    assert transitions.at[edge, "p90_hours"] == pytest.approx(3.8)


def test_negative_duration_rejected(events):
    events.at[1, "timestamp"] = pd.Timestamp("2015-12-31T23:00:00Z")
    for fn in (
        discovery.discover_transitions,
        resource_analysis.analyze_handoffs,
        resource_analysis.analyze_handoff_duration,
    ):
        with pytest.raises(ValueError, match="Negative"):
            fn(events)


def test_bottlenecks_filter_by_distinct_cases(events):
    report = diagnosis.detect_bottlenecks(events, min_cases=2)
    assert len(report) == 1
    row = report.iloc[0]
    assert isinstance(row, pd.Series)
    assert row["activity"] == "A_Create Application"
    assert row["aggregate_elapsed_hours"] == pytest.approx(6)
    assert row["p90_delay_rank"] == 1


def test_lifecycle_aware_repeats(events):
    application = diagnosis.analyze_application_repeats(events).set_index("activity")
    assert application.loc["A_Validating", "extra_occurrences"] == 1
    assert application.loc["A_Complete", "repeated_cases"] == 0
    work = diagnosis.analyze_work_repeats(events).set_index("activity")
    row = work.loc["W_Validate application"]
    assert isinstance(row, pd.Series)
    assert row["total_occurrences"] == 2  # start/resume do not count as schedules
    assert row["extra_occurrences"] == 1
    assert row["repeat_rate_pct"] == 100
    assert diagnosis.analyze_lifecycle(events)["event_count"].sum() == len(events)


def test_resource_coverage_and_handoffs(events):
    workload = resource_analysis.analyze_resource_workload(events)
    assert workload["event_count"].sum() == len(events) - 1
    coverage = resource_analysis.analyze_activity_resources(events).set_index("activity")
    assert coverage.loc["W_Validate application", "assigned_events"] == 3
    report = resource_analysis.analyze_handoffs(events).set_index(["activity", "next_activity"])
    edge = ("A_Create Application", "A_Complete")
    assert report.at[edge, "comparable_cases"] == 2
    assert report.at[edge, "handoff_cases"] == 1
    assert report.at[edge, "handoff_count"] == 1
    assert report.at[edge, "handoff_rate_pct"] == pytest.approx(50)
    durations = resource_analysis.analyze_handoff_duration(events).set_index(
        ["activity", "next_activity", "is_handoff"]
    )
    assert durations.loc[
        ("A_Create Application", "A_Complete", True), "mean_elapsed_hours"
    ] == pytest.approx(2)
    assert durations.loc[
        ("A_Create Application", "A_Complete", False), "mean_elapsed_hours"
    ] == pytest.approx(4)
    assert report["comparable_transitions"].sum() == len(events) - 2 - 2


@pytest.fixture
def snapshot(tmp_path, events):
    # Explicit timestamps independent of the case IDs and file order.
    day = datetime(2016, 1, 1, tzinfo=UTC)
    cases = pd.DataFrame(
        [
            ("c1", "pending", day, day + timedelta(hours=10), 10.0),
            ("c2", "cancelled", day + timedelta(days=1), day + timedelta(hours=29), 5.0),
            ("cross", "denied", day, day + timedelta(days=1), 24.0),
            ("open", "open", day, pd.NaT, None),
            ("ambiguous", "ambiguous", day, pd.NaT, None),
        ],
        columns=["case_id", "case_status", "start_timestamp", "terminal_timestamp", "tat_hours"],
    )
    cases.to_parquet(tmp_path / "case_summary.parquet", index=False)
    extra = pd.DataFrame([
        {"case_id": cid, "activity": "A_Create Application", "event_index": 0,
         "timestamp": day, "lifecycle": "complete", "resource_id": "r1"}
        for cid in ("cross", "open")
    ])
    cross_end = extra.loc[extra["case_id"].eq("cross")].copy()
    cross_end["activity"] = "A_Denied"
    cross_end["event_index"] = 1
    cross_end["timestamp"] = day + timedelta(days=1)
    prediction = pd.concat([events, extra, cross_end], ignore_index=True)
    prediction.iloc[::-1].to_parquet(tmp_path / "prediction_events.parquet", index=False)
    # The retrospective table contains a post-decision W event that must not be counted.
    post = events.iloc[[2]].copy()
    post["event_index"] = 10
    post["timestamp"] = day + timedelta(hours=11)
    pd.concat([prediction, post]).to_parquet(tmp_path / "clean_events.parquet", index=False)
    return tmp_path


def test_impact_uses_prediction_events_and_excludes_ambiguous(snapshot):
    cases = impact_analysis.build_case_features(snapshot).set_index("case_id")
    assert "ambiguous" not in cases.index
    assert cases.loc["c1", "validation_schedule_count"] == 2
    assert cases.loc["c1", "validation_count"] == 2
    assert not cases.loc["open", "is_completed"]
    report = impact_analysis.compare_cohorts(cases.reset_index(), "validation_count").set_index(
        "cohort"
    )
    assert report.loc["0", "total_cases"] == 3
    assert report.loc["0", "completed_cases"] == 2
    assert report.loc["0", "cancellation_rate_pct"] == pytest.approx(50)
    assert report.loc["2+", "median_tat_days"] == pytest.approx(10 / 24)
    outcome = impact_analysis.compare_by_outcome(cases.reset_index(), "validation_count")
    assert set(outcome["case_status"]) == {"pending", "denied", "cancelled"}


def test_chronological_split_excludes_crossing_open_and_ambiguous(snapshot):
    train, test, metadata = structured_discovery.split_cases(snapshot, "2016-01-02T00:00:00Z")
    assert train == {"c1"}
    assert test == {"c2"}
    assert metadata["eligible_completed_cases"] == 3
    assert metadata["excluded_crossing_cases"] == 1
    assert metadata["excluded_open_cases"] == 1


def test_application_projection_preserves_order(snapshot):
    log = structured_discovery.build_application_log(snapshot, {"c1", "c2"})
    assert [trace.attributes["concept:name"] for trace in log] == ["c1", "c2"]
    assert [event["concept:name"] for event in log[0]] == [
        "A_Create Application", "A_Complete", "A_Validating", "A_Incomplete",
        "A_Validating", "A_Pending",
    ]
    with pytest.raises(ValueError, match="no application trace"):
        structured_discovery.build_application_log(snapshot, {"missing"})


def test_dfg_frequency_duration_and_boundaries(events):
    frequency, performance, starts, ends = visualization.build_dfg(events)
    edge = ("A_Create Application", "A_Complete")
    assert frequency[edge] == 2
    assert performance[edge]["mean"] == pytest.approx(3 * 3600)
    assert starts == {"A_Create Application": 2}
    assert ends == {"A_Pending": 1, "A_Cancelled": 1}


def test_dfg_svg_output(tmp_path, events):
    path = tmp_path / "frequency.svg"
    visualization.save_frequency_graph(events, path, "Synthetic")
    assert ElementTree.parse(path).getroot().tag.endswith("svg")
    path = tmp_path / "performance.svg"
    visualization.save_performance_graph(events, path)
    assert ElementTree.parse(path).getroot().tag.endswith("svg")


def make_trace(case_id, activities):
    return Trace(
        [Event({"concept:name": name}) for name in activities],
        attributes={"concept:name": case_id},
    )


def test_real_token_replay_recognizes_missing_activity():
    path = ["A_Create Application", "A_Complete", "A_Pending"]
    training = EventLog([make_trace("train", path)])
    tree = pm4py.discover_process_tree_inductive(training, multi_processing=False)
    net, initial, final = pm4py.convert_to_petri_net(tree)
    held_out = EventLog([
        make_trace("fit", path),
        make_trace("skip", [path[0], path[-1]]),
        make_trace("unknown", [path[0], "A_Unknown", *path[1:]]),
    ])
    result = conformance.evaluate_conformance(held_out, net, initial, final).set_index("case_id")
    assert bool(result.loc["fit", "is_fit"])
    assert not bool(result.loc["skip", "is_fit"])
    assert not bool(result.loc["unknown", "is_fit"])
    assert result.loc["unknown", "unknown_activities"] == "A_Unknown"
    summary = conformance.summarize_conformance(result.reset_index())
    assert summary["fitting_cases"] == 1
    assert summary["non_fitting_cases"] == 2
    assert summary["cases_without_a_complete"] == 1
    assert 0 <= summary["log_fitness"] < 1
    deviations = conformance.analyze_deviation_patterns(result.reset_index())
    assert deviations["case_count"].sum() == 2


def test_structured_discovery_and_conformance_cli(tmp_path, snapshot, monkeypatch):
    # Default percentile split needs enough earlier, fully completed training cases.
    cases = pd.read_parquet(snapshot / "case_summary.parquet")
    prediction = pd.read_parquet(snapshot / "prediction_events.parquet")
    earlier = cases.loc[cases["case_id"].eq("c1")].copy()
    earlier["case_id"] = "earlier"
    earlier["start_timestamp"] = earlier["start_timestamp"].map(
        lambda stamp: stamp.to_pydatetime() - timedelta(days=2)
    )
    earlier["terminal_timestamp"] = earlier["terminal_timestamp"].map(
        lambda stamp: stamp.to_pydatetime() - timedelta(days=2)
    )
    earlier_events = prediction.loc[prediction["case_id"].eq("c1")].copy()
    earlier_events["case_id"] = "earlier"
    earlier_events["timestamp"] = earlier_events["timestamp"].map(
        lambda stamp: stamp.to_pydatetime() - timedelta(days=2)
    )
    pd.concat([cases, earlier]).to_parquet(snapshot / "case_summary.parquet", index=False)
    pd.concat([prediction, earlier_events]).to_parquet(
        snapshot / "prediction_events.parquet", index=False
    )
    # Set the cross case's start near the end so the automatic cutoff has a test case.
    cases = pd.read_parquet(snapshot / "case_summary.parquet")
    cases.loc[cases["case_id"].eq("cross"), "start_timestamp"] = pd.Timestamp(
        "2016-01-01T12:00:00Z"
    )
    cases.to_parquet(snapshot / "case_summary.parquet", index=False)
    prediction = pd.read_parquet(snapshot / "prediction_events.parquet")
    prediction.loc[
        prediction["case_id"].eq("cross") & prediction["event_index"].eq(0), "timestamp"
    ] = pd.Timestamp("2016-01-01T12:00:00Z")
    prediction.to_parquet(snapshot / "prediction_events.parquet", index=False)
    model_dir = tmp_path / "models"
    monkeypatch.setattr(sys, "argv", [
        "structured_discovery", "--snapshot", str(snapshot), "--output", str(model_dir),
    ])
    structured_discovery.main()
    assert (model_dir / "application_petri_net.pnml").is_file()
    assert ElementTree.parse(model_dir / "application_bpmn.svg").getroot().tag.endswith("svg")
    output = tmp_path / "conformance"
    monkeypatch.setattr(sys, "argv", [
        "conformance", "--snapshot", str(snapshot), "--model-dir", str(model_dir),
        "--output", str(output),
    ])
    conformance.main()
    result = pd.read_csv(output / "case_conformance.csv")
    assert set(result["case_id"]) == {"c2", "cross"}
