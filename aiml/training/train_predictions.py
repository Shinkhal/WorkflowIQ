"""Train, evaluate and publish the two WorkflowIQ predictive monitoring models."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, mean_squared_error
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

from aiml.evaluation.prediction_splits import SPLITS, chronological_splits
from aiml.features.prediction_prefixes import build_prefixes
from aiml.features.prefix_features import NUMERIC_FIELDS
from aiml.predictive_monitoring.inference import MODEL_VERSION

DEPTHS = (7, 11, 15)
SEED = 42
TARGETS = {
    "next_activity": ("next_activity", "next_activity_observed_at"),
    "remaining_tat": ("remaining_tat_hours", "remaining_tat_observed_at"),
}
LENGTH_BANDS = ("1", "2–5", "6–10", "11–20", "21+")


def _read_frame(prefixes: Path, snapshot: Path) -> pd.DataFrame:
    frame = pq.read_table(prefixes / "prefixes.parquet").flatten().to_pandas()
    frame.columns = frame.columns.str.split(".").str[-1]
    cases = pq.read_table(snapshot / "case_summary.parquet",
                          columns=["case_id", "case_status"]).to_pandas()
    return frame.join(cases.set_index("case_id")["case_status"], on="case_id", validate="many_to_one")


def _matrix(frame: pd.DataFrame, activities: list[str]) -> np.ndarray:
    numeric = frame[list(NUMERIC_FIELDS)].fillna({"last_gap_hours": -1}).to_numpy(np.float32)
    observed = frame["last_activity"].to_numpy()
    categories = np.equal(observed[:, None], np.asarray(activities)[None, :])
    return np.column_stack((numeric, categories))


def _score(y, predicted, classification: bool) -> dict:
    if classification:
        return {"accuracy": float(accuracy_score(y, predicted)),
                "macro_f1": float(f1_score(y, predicted, average="macro", zero_division=0))}
    return {"mae_hours": float(mean_absolute_error(y, predicted)),
            "rmse_hours": float(mean_squared_error(y, predicted) ** 0.5)}


def _constant(train, classification: bool) -> str | float:
    if classification:
        return str(pd.Series(train).mode().iloc[0])
    return float(np.median(train))


def _serialize_tree(model, classification: bool) -> list[list]:
    tree = model.tree_
    leaves = model.classes_[tree.value[:, 0, :].argmax(axis=1)] if classification else (
        tree.value[:, 0, 0]
    )
    return [
        [str(leaves[index]) if classification else float(leaves[index])]
        if left == -1 else [int(tree.feature[index]), float(tree.threshold[index]), int(left),
                            int(tree.children_right[index])]
        for index, left in enumerate(tree.children_left)
    ]


def _evaluate(y, baseline, selected, groups, classification: bool) -> dict:
    def comparison(mask) -> dict:
        actual = y[mask]
        return {
            "prefixes": len(actual),
            "baseline": _score(actual, baseline[mask], classification) if len(actual) else None,
            "selected": _score(actual, selected[mask], classification) if len(actual) else None,
        }

    return {
        "overall": comparison(np.ones(len(y), dtype=bool)),
        "by_prefix_length": {
            band: comparison(groups["band"].eq(band).to_numpy()) for band in LENGTH_BANDS
        },
        "by_case_outcome": {
            status: comparison(groups["case_status"].eq(status).to_numpy())
            for status in sorted(groups["case_status"].unique())
        },
    }


def _fit_target(name: str, frame: pd.DataFrame, splits, matrix: np.ndarray) -> tuple[dict, dict]:
    value, time = TARGETS[name]
    classification = name == "next_activity"
    masks = {split: splits.mature(frame, split, time).to_numpy() for split in SPLITS}
    if any(not mask.any() for mask in masks.values()):
        raise ValueError(f"Each split must contain mature {name} labels.")
    labels = frame[value].to_numpy()
    if classification:
        labels = labels.astype(str)
    train, validation = masks["train"], masks["validation"]
    x_train, y_train = matrix[train], labels[train]
    x_validation, y_validation = matrix[validation], labels[validation]
    constant = _constant(y_train, classification)
    baseline_name = "most_frequent_activity" if classification else "median_remaining_hours"
    metric = "macro_f1" if classification else "mae_hours"
    best_score = _score(y_validation, np.repeat(constant, len(y_validation)), classification)[metric]
    trials = [{"model": baseline_name, metric: best_score}]
    best = None
    estimator = DecisionTreeClassifier if classification else DecisionTreeRegressor
    for depth in DEPTHS:
        tree = estimator(max_depth=depth, min_samples_leaf=50, random_state=SEED)
        tree.fit(x_train, y_train)
        score = _score(y_validation, tree.predict(x_validation), classification)[metric]
        trials.append({"model": f"decision_tree_depth_{depth}", metric: score})
        if (score > best_score if classification else score < best_score):
            best = tree
            best_score = score

    selected_name = f"decision_tree_depth_{best.max_depth}" if best is not None else baseline_name
    nodes = _serialize_tree(best, classification) if best is not None else [[constant]]
    reports = {}
    for split in ("validation", "test"):
        mask = masks[split]
        y = labels[mask]
        baseline = np.repeat(constant, len(y))
        prediction = best.predict(matrix[mask]) if best is not None else baseline
        reports[split] = _evaluate(y, baseline, prediction, frame.loc[mask], classification)
    return (
        {"name": selected_name, "nodes": nodes, "holdout": reports["test"]["overall"]},
        {
            "baseline": baseline_name, "selected": selected_name,
            "selection_metric": metric, "validation_trials": trials,
            "label_counts": {split: int(mask.sum()) for split, mask in masks.items()},
            "maturity_exclusions": {
                split: int((splits.membership.eq(split) & frame[value].notna()).sum()) - int(mask.sum())
                for split, mask in masks.items()
            },
            **reports,
        },
    )


def _digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def train(snapshot: Path, output: Path) -> dict:
    """Publish one immutable model bundle and return its evaluation report."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    inputs = {file: _digest(snapshot / file)
              for file in ("prediction_events.parquet", "case_summary.parquet")}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".prediction-model-", dir=output.parent) as temporary:
        work = Path(temporary)
        build_prefixes(snapshot, work / "prefixes")
        frame = _read_frame(work / "prefixes", snapshot)
        splits = chronological_splits(frame)
        train_labels = np.logical_or.reduce([
            splits.mature(frame, "train", time).to_numpy() for _, time in TARGETS.values()
        ])
        activities = sorted(frame.loc[train_labels, "last_activity"].unique())
        matrix = _matrix(frame, activities)
        frame["band"] = pd.cut(
            frame["prefix_length"], bins=[0, 1, 5, 10, 20, np.inf], labels=LENGTH_BANDS,
        )
        frame["split"] = splits.membership
        cases = frame.groupby("case_id", as_index=False).agg(
            start=("observed_at", "min"), split=("split", "first"),
        )
        published = work / "bundle"
        published.mkdir()
        cases.to_parquet(published / "case_splits.parquet", index=False)
        timestamp = datetime.now(UTC).isoformat()
        model = {"version": MODEL_VERSION, "trained_at": timestamp, "activities": activities}
        report = {
            "version": MODEL_VERSION, "trained_at": timestamp,
            "input_sha256": inputs, "seed": SEED,
            "software": {name: version(name) for name in ("numpy", "pandas", "pyarrow", "scikit-learn")},
            "split": {
                "validation_start": splits.validation_start.isoformat(),
                "test_start": splits.test_start.isoformat(),
                "cases": {k: int(v) for k, v in cases["split"].value_counts().items()},
            },
            "prefixes": len(frame), "targets": {},
        }
        for name in TARGETS:
            print(f"Fitting and evaluating {name}...", flush=True)
            model[name], report["targets"][name] = _fit_target(name, frame, splits, matrix)
        if any(_digest(snapshot / name) != digest for name, digest in inputs.items()):
            raise ValueError("Curated inputs changed during training.")
        for filename, content in (("model.json", model), ("evaluation.json", report)):
            (published / filename).write_text(
                json.dumps(content, indent=2, allow_nan=False) + "\n", encoding="utf-8",
            )
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Output already exists: {output}")
        published.rename(output)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True, help="Curated snapshot directory")
    parser.add_argument("--output", type=Path, required=True, help="New local model directory")
    args = parser.parse_args()
    try:
        report = train(args.snapshot, args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Prediction training failed: {exc}\n")
    print(json.dumps({name: data["test"]["overall"] for name, data in report["targets"].items()},
                     indent=2))
    print(f"Published model and evaluation to {args.output}")


if __name__ == "__main__":
    main()
