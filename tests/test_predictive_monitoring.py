from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from aiml.evaluation.prediction_splits import chronological_splits
from aiml.predictive_monitoring.inference import feature_values, predict_features
from aiml.training.train_predictions import _serialize_tree, train
from backend.app.main import app
from bigdata.quality.case_semantics import START_ACTIVITY
from bigdata.quality.curate_events import CASE_SCHEMA, PREFIX_SCHEMA

START = datetime(2016, 1, 1, tzinfo=UTC)
TOKEN = "a" * 32
HEADERS = {"Authorization": f"Bearer {TOKEN}"}


def test_chronological_cases_and_target_specific_label_cutoffs():
    days = pd.date_range("2016-01-01", periods=10, tz="UTC")
    frame = pd.DataFrame({"case_id": list(range(10)), "observed_at": days})
    frame["next_known"] = frame["observed_at"]
    frame["tat_known"] = frame["observed_at"]
    frame.loc[6, "tat_known"] = days[7]
    frame.loc[7, "next_known"] = days[8]
    frame.loc[8, "observed_at"] = days[7]
    frame.loc[8, "next_known"] = days[9]
    frame.loc[9, "tat_known"] = pd.NaT
    frame = pd.concat([frame, frame.iloc[[0]].assign(observed_at=days[9], next_known=days[9])],
                      ignore_index=True)

    splits = chronological_splits(frame)
    assert splits.validation_start == days[7]
    assert splits.test_start == days[9]
    assert splits.membership.iloc[[7, 8]].tolist() == ["validation", "validation"]
    assert splits.membership.iloc[[0, -1]].tolist() == ["train", "train"]
    assert splits.mature(frame, "train", "next_known").iloc[6]
    assert not splits.mature(frame, "train", "tat_known").iloc[6]
    assert not splits.mature(frame, "train", "next_known").iloc[-1]
    assert not splits.mature(frame, "validation", "next_known").iloc[8]
    assert not splits.mature(frame, "test", "tat_known").iloc[9]


def test_portable_models_match_training_library_at_thresholds():
    activities = [START_ACTIVITY, "W_Validate application"]
    rows = [
        {"last_activity": activity, "prefix_length": length,
         "elapsed_hours": hours, "last_gap_hours": gap}
        for activity, length, hours, gap in [
            (START_ACTIVITY, 1, 0, None),
            (activities[1], 2, 1, 1),
            (activities[1], 3, 3, 2),
            ("unseen activity", 4, 5, 2),
        ]
    ]
    matrix = np.array([feature_values(row, activities) for row in rows])
    classifier = DecisionTreeClassifier(random_state=42).fit(matrix, ["A", "B", "B", "C"])
    regressor = DecisionTreeRegressor(random_state=42).fit(matrix, [0, 3, 1, 5])
    model = {
        "activities": activities,
        "next_activity": {"nodes": _serialize_tree(classifier, True)},
        "remaining_tat": {"nodes": _serialize_tree(regressor, False)},
    }
    for row, label, hours in zip(rows, classifier.predict(matrix), regressor.predict(matrix),
                                 strict=True):
        assert predict_features(model, row) == {
            "next_activity": label, "remaining_tat_hours": hours,
        }


def test_train_publish_and_serve_prediction(tmp_path, monkeypatch):
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    events = []
    cases = []
    for index in range(10):
        case_id = str(index)
        start = START + timedelta(days=index * 2)
        terminal = start + timedelta(hours=index + 2)
        cases.append({
            "case_id": case_id, "case_status": "pending", "is_completed": True,
            "terminal_timestamp": terminal, "terminal_activity": "A_Pending",
            "terminal_event_index": 1,
        })
        for position, (activity, timestamp) in enumerate([
            (START_ACTIVITY, start), ("A_Pending", terminal),
        ]):
            events.append({"case_id": case_id, "event_index": position,
                           "activity": activity, "timestamp": timestamp})
    pq.write_table(pa.Table.from_pylist(events, schema=PREFIX_SCHEMA),
                   snapshot / "prediction_events.parquet")
    pq.write_table(pa.Table.from_pylist(cases, schema=CASE_SCHEMA), snapshot / "case_summary.parquet")

    output = tmp_path / "bundle"
    evaluation = train(snapshot, output)
    assert evaluation["split"]["cases"] == {"train": 7, "validation": 1, "test": 2}
    assert evaluation["targets"]["remaining_tat"]["test"]["overall"]["baseline"]["mae_hours"] == 5.5
    assert pq.read_table(output / "case_splits.parquet").num_rows == 10

    monkeypatch.setenv("WORKFLOWIQ_PREDICTION_MODEL_DIR", str(output))
    monkeypatch.setenv("WORKFLOWIQ_ANALYTICS_TOKEN", TOKEN)
    with TestClient(app) as client:
        info = client.get("/api/v1/predictions/model", headers=HEADERS)
        assert info.status_code == 200
        assert info.headers["Cache-Control"] == "no-store"
        assert info.json()["remaining_tat_holdout"]["prefixes"] == 2
        assert "nodes" not in info.json()

        path = "/api/v1/predictions/prefix"
        prefix = [{"activity": START_ACTIVITY, "timestamp": START.isoformat()}]
        assert client.post(path, json={"events": prefix}).status_code == 401
        response = client.post(path, headers=HEADERS, json={"events": prefix})
        assert response.status_code == 200
        assert response.json() == {"next_activity": "A_Pending", "remaining_tat_hours": 5.0}

        invalid = [
            {"activity": "A_Pending", "timestamp": START.isoformat()},
            {"activity": "A_Complete", "timestamp": (START - timedelta(hours=1)).isoformat()},
            {"activity": "A_Complete", "timestamp": "2016-01-01T01:00:00"},
        ]
        for event in invalid:
            assert client.post(path, headers=HEADERS,
                               json={"events": prefix + [event]}).status_code == 422

        monkeypatch.setenv("WORKFLOWIQ_PREDICTION_MODEL_DIR", str(tmp_path / "missing"))
        assert client.get("/api/v1/predictions/model", headers=HEADERS).status_code == 503
