"""Load and serve a versioned, data-only model without the training dependencies."""

import json
import math
import struct
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from aiml.features.prefix_features import NUMERIC_FIELDS, numeric_features, observed_features
from bigdata.quality.case_semantics import START_ACTIVITY, TERMINALS

MODEL_VERSION = 1
MAX_EVENTS = 2048


def feature_values(features: dict, vocabulary: list[str]) -> list[float]:
    activity = features["last_activity"]
    return numeric_features(features) + [float(activity == value) for value in vocabulary]


def _tree_value(nodes: list[list], values: list[float]) -> str | float:
    index = 0
    while len(nodes[index]) != 1:
        feature, threshold, left, right = nodes[index]
        index = left if values[feature] <= threshold else right
    return nodes[index][0]


def _float32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def predict_features(model: dict, features: dict) -> dict:
    values = [_float32(value) for value in feature_values(features, model["activities"])]
    return {
        "next_activity": _tree_value(model["next_activity"]["nodes"], values),
        "remaining_tat_hours": _tree_value(model["remaining_tat"]["nodes"], values),
    }


def predict_prefix(model: dict, events: list[tuple[str, datetime]]) -> dict:
    if not 1 <= len(events) <= MAX_EVENTS or events[0][0] != START_ACTIVITY:
        raise ValueError("Start the prefix with A_Create Application.")
    last_time = events[0][1]
    for index, (activity, timestamp) in enumerate(events):
        if timestamp.utcoffset() is None or timestamp < last_time:
            raise ValueError("Supply timezone-aware events in observation order.")
        if activity in TERMINALS or (index and activity == START_ACTIVITY):
            raise ValueError("Supply a single observed application prefix before its decision.")
        last_time = timestamp
    activity, timestamp = events[-1]
    previous = events[-2][1] if len(events) > 1 else None
    features = observed_features(activity, len(events), events[0][1], timestamp, previous)
    return predict_features(model, features)


def _validate_tree(nodes: list, width: int, *, classification: bool) -> None:
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Invalid model tree.")
    for index, node in enumerate(nodes):
        if not isinstance(node, list) or len(node) not in (1, 4):
            raise ValueError("Invalid model node.")
        if len(node) == 1:
            value = node[0]
            valid = isinstance(value, str) and bool(value) if classification else (
                type(value) in (float, int) and math.isfinite(value) and value >= 0
            )
            if not valid:
                raise ValueError("Invalid model prediction.")
        else:
            feature, threshold, left, right = node
            if (
                type(feature) is not int or not 0 <= feature < width
                or type(threshold) not in (int, float) or not math.isfinite(threshold)
                or any(type(child) is not int or not index < child < len(nodes)
                       for child in (left, right))
            ):
                raise ValueError("Invalid model split.")


@lru_cache(maxsize=4)
def load_model(path: Path, modified_ns: int, size: int) -> dict:
    """Cache validated model data by file identity for successive requests."""
    if size > 8 * 1024 * 1024:
        raise ValueError("Prediction model is too large.")
    with path.open(encoding="utf-8") as stream:
        model = json.load(stream)
    if not isinstance(model, dict) or model.get("version") != MODEL_VERSION:
        raise ValueError("Unsupported prediction model version.")
    activities = model["activities"]
    if (
        not isinstance(activities, list) or len(activities) > 1000
        or any(not isinstance(activity, str) or not activity for activity in activities)
        or len(set(activities)) != len(activities) or START_ACTIVITY not in activities
    ):
        raise ValueError("Invalid model activity vocabulary.")
    for target in ("next_activity", "remaining_tat"):
        _validate_tree(model[target]["nodes"], len(NUMERIC_FIELDS) + len(activities),
                       classification=target == "next_activity")
    return model
