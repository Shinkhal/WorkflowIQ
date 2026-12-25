"""Read approved, immutable local report bundles; do not run analytical jobs."""

import csv
import hashlib
import io
import json
import re
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from aiml.process_mining.report_contract import (
    CSV_SCHEMAS,
    REPORT_CONTRACT_VERSION,
    REQUIRED_REPORTS,
    validate_cell,
)
from backend.app.core.analytics import RUN_ID, AnalyticsSettings
from backend.app.schemas.analytics import RunMetadata

MAX_MANIFEST_BYTES = 256 * 1024
MAX_REPORT_BYTES = 8 * 1024 * 1024
MAX_VARIANTS_BYTES = 32 * 1024 * 1024
SHA256 = re.compile(r"[0-9a-f]{64}\Z")

# Only static, named visualizations may be served (after sanitization).
VISUAL_REPORTS = {
    "frequency-dfg": "frequency_dfg.svg",
    "performance-dfg": "performance_dfg.svg",
    "application-dfg": "application_dfg.svg",
    "lifecycle-dfg": "lifecycle_dfg.svg",
    "application-bpmn": "models/application_bpmn.svg",
    "application-petri-net": "models/application_petri_net.svg",
    "application-process-tree": "models/application_process_tree.svg",
}

# Exclude individual case/resource records and handoff durations without distinct-case support.
EXPOSED_REPORTS = frozenset({
    "discovery_summary.json",
    "models/model_summary.json",
    "conformance/conformance_summary.json",
    "activity_statistics.csv",
    "bottleneck_candidates.csv",
    "activity_resources.csv",
    "conformance/conformance_by_outcome.csv",
    "process_variants.csv",
    "transition_statistics.csv",
    "lifecycle_statistics.csv",
    "application_repeats.csv",
    "work_schedule_repeats.csv",
    "operational_impact.csv",
    "impact_by_outcome.csv",
    "resource_handoffs.csv",
    "conformance/deviation_patterns.csv",
    *VISUAL_REPORTS.values(),
})


class UnknownRun(Exception):
    """Run has not been approved for this service."""


class InvalidReport(Exception):
    """An approved bundle is missing, incompatible or corrupt."""


def _safe_read(path: Path, limit: int) -> bytes:
    # Resolve before opening; reject symlinks/junctions in the report tree.
    # Storage itself must be controlled by a trusted operator, not API callers.
    if path.resolve(strict=True) != path or not path.is_file():
        raise InvalidReport("Unsafe report path")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise InvalidReport("Report exceeds size limit")
    return data


def _object(raw: bytes) -> dict:
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError("Non-finite JSON constant")

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys,
                       parse_constant=reject_constant)
    if not isinstance(value, dict):
        raise TypeError("Expected JSON object")
    return value


def _valid_timestamp(value: str) -> bool:
    return isinstance(value, str) and datetime.fromisoformat(value).utcoffset() is not None


class ReportBundle:
    def __init__(self, settings: AnalyticsSettings, run_id: str):
        if not RUN_ID.fullmatch(run_id) or run_id not in settings.run_ids:
            raise UnknownRun
        self.directory = settings.root / run_id
        try:
            manifest = _object(_safe_read(self.directory / "run_manifest.json",
                                         MAX_MANIFEST_BYTES))
            if (
                manifest["manifest_version"] != "1.0"
                or manifest["report_contract_version"] != REPORT_CONTRACT_VERSION
                or type(manifest["output_file_count"]) is not int
                or manifest["output_file_count"] != len(REQUIRED_REPORTS)
                or not _valid_timestamp(manifest["generated_at_utc"])
            ):
                raise ValueError("Unsupported manifest")
            inventory = manifest["output_files"]
            if not isinstance(inventory, dict) or set(inventory) != REQUIRED_REPORTS:
                raise ValueError("Manifest inventory mismatch")
            for info in inventory.values():
                if (
                    not isinstance(info, dict)
                    or type(info.get("size_bytes")) is not int
                    or info["size_bytes"] < 0
                    or not isinstance(info.get("sha256"), str)
                    or not SHA256.fullmatch(info["sha256"])
                ):
                    raise ValueError("Invalid report metadata")
            self.inventory = inventory
            self.metadata = RunMetadata(
                run_id=run_id, report_contract_version=REPORT_CONTRACT_VERSION,
                generated_at_utc=manifest["generated_at_utc"],
            )
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            raise InvalidReport("Invalid report manifest") from exc

    def read(self, name: str) -> bytes:
        if name not in EXPOSED_REPORTS:
            raise InvalidReport("Report is not exposed")
        info = self.inventory[name]
        try:
            limit = MAX_VARIANTS_BYTES if name == "process_variants.csv" else MAX_REPORT_BYTES
            if info["size_bytes"] > limit:
                raise InvalidReport("Report exceeds size limit")
            raw = _safe_read(self.directory / name, limit)
            if len(raw) != info["size_bytes"] or hashlib.sha256(raw).hexdigest() != info["sha256"]:
                raise InvalidReport("Report checksum mismatch")
            return raw
        except (OSError, RuntimeError) as exc:
            raise InvalidReport("Report unavailable") from exc

    def json(self, name: str) -> dict:
        try:
            return _object(self.read(name))
        except (UnicodeError, ValueError, TypeError) as exc:
            raise InvalidReport("Invalid JSON report") from exc

    def csv(self, name: str) -> Iterator[dict]:
        try:
            fields = dict(token.split(":") for token in CSV_SCHEMAS[name].split())
            reader = csv.DictReader(io.StringIO(self.read(name).decode("utf-8"), newline=""),
                                    strict=True)
            if reader.fieldnames != list(fields):
                raise ValueError("Unexpected CSV columns")
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("Invalid CSV row")
                typed = {}
                for column, kind in fields.items():
                    value = row[column]
                    validate_cell(value, kind)
                    if kind.endswith("?") and value == "":
                        typed[column] = None
                    elif kind.rstrip("?") == "i":
                        typed[column] = int(value)
                    elif kind.rstrip("?") == "f":
                        typed[column] = float(value)
                    elif kind.rstrip("?") == "b":
                        typed[column] = value == "True"
                    else:
                        typed[column] = value
                yield typed
        except (UnicodeError, ValueError, TypeError, KeyError, csv.Error) as exc:
            raise InvalidReport("Invalid CSV report") from exc
