"""Observed-sequence features shared by training and inference."""

from datetime import datetime

NUMERIC_FIELDS = ("prefix_length", "elapsed_hours", "last_gap_hours")


def observed_features(
    activity: str, length: int, first: datetime, last: datetime, previous: datetime | None,
) -> dict:
    return {
        "last_activity": activity,
        "prefix_length": length,
        "elapsed_hours": (last - first).total_seconds() / 3600,
        "last_gap_hours": (last - previous).total_seconds() / 3600 if previous else None,
    }


def numeric_features(features: dict) -> list[float]:
    gap = features["last_gap_hours"]
    return [features["prefix_length"], features["elapsed_hours"], -1 if gap is None else gap]
