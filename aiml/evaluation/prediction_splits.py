"""Case-level chronological assignment and independent target maturity masks."""

from dataclasses import dataclass

import pandas as pd

SPLITS = ("train", "validation", "test")


@dataclass(frozen=True)
class PrefixSplits:
    membership: pd.Series
    validation_start: pd.Timestamp
    test_start: pd.Timestamp

    def mature(self, frame: pd.DataFrame, split: str, observed_column: str) -> pd.Series:
        known_at = frame[observed_column]
        upper = {"train": self.validation_start, "validation": self.test_start, "test": None}[split]
        mature = known_at.notna() if upper is None else known_at.lt(upper)
        return self.membership.eq(split) & mature


def chronological_splits(frame: pd.DataFrame) -> PrefixSplits:
    starts = frame.groupby("case_id", sort=False)["observed_at"].min().sort_values()
    distinct = pd.Index(starts.unique())
    if len(distinct) < 3:
        raise ValueError("Chronological evaluation needs at least three distinct case starts.")
    # Snap the case-count quantiles to timestamp groups, keeping each split nonempty.
    validation_group = distinct.searchsorted(starts.iloc[int(len(starts) * 0.70)])
    validation_group = min(max(1, validation_group), len(distinct) - 2)
    test_group = distinct.searchsorted(starts.iloc[int(len(starts) * 0.85)])
    test_group = max(validation_group + 1, test_group)
    validation_start = distinct[validation_group]
    test_start = distinct[test_group]
    case_splits = pd.Series("train", index=starts.index)
    case_splits.loc[starts >= validation_start] = "validation"
    case_splits.loc[starts >= test_start] = "test"
    return PrefixSplits(frame["case_id"].map(case_splits), validation_start, test_start)
