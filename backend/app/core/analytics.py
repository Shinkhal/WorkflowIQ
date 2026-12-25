"""Opt-in configuration for the internal analytics API."""

import os
import re
from dataclasses import dataclass
from pathlib import Path

RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")


@dataclass(frozen=True)
class AnalyticsSettings:
    root: Path
    run_ids: frozenset[str]
    token: str

    @classmethod
    def from_env(cls) -> "AnalyticsSettings":
        root = Path(os.getenv("WORKFLOWIQ_REPORT_ROOT", "artifacts/reports")).resolve()
        run_ids = frozenset(
            item.strip()
            for item in os.getenv("WORKFLOWIQ_REPORT_RUNS", "").split(",")
            if item.strip()
        )
        token = os.getenv("WORKFLOWIQ_ANALYTICS_TOKEN", "")
        # No implicit discovery, default credentials or unauthenticated analytics.
        if not run_ids or any(not RUN_ID.fullmatch(item) for item in run_ids):
            raise ValueError("Analytics requires approved run IDs")
        if len(token) < 32 or not token.isascii() or any(c.isspace() for c in token):
            raise ValueError("Analytics requires a strong access token")
        return cls(root=root, run_ids=run_ids, token=token)
