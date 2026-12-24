"""Versioned contract for the published process-mining report bundle."""

import csv
import json
import math
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

REPORT_CONTRACT_VERSION = "1.0"

# s: text, i: nonnegative integer, f: finite number, b: boolean,
# t: timezone-aware ISO timestamp, ?: nullable field.
TRANSITION = (
    "activity:s next_activity:s frequency:i case_count:i mean_hours:f "
    "median_hours:f p90_hours:f max_hours:f"
)
REPEATS = (
    "activity:s affected_cases:i total_occurrences:i repeated_cases:i "
    "extra_occurrences:i max_occurrences:i repeat_rate_pct:f"
)
CSV_SCHEMAS = {
    "activity_statistics.csv": "activity:s event_count:i case_count:i",
    "process_variants.csv": "variant:s case_count:i percentage:f activity_count:i",
    "transition_statistics.csv": TRANSITION,
    "bottleneck_candidates.csv": (
        TRANSITION + " aggregate_elapsed_hours:f median_delay_rank:i p90_delay_rank:i"
    ),
    "application_repeats.csv": REPEATS,
    "work_schedule_repeats.csv": REPEATS,
    "lifecycle_statistics.csv": "activity:s lifecycle:s? event_count:i case_count:i",
    "operational_impact.csv": (
        "feature:s cohort:s total_cases:i completed_cases:i open_cases:i tat_observations:i "
        "mean_tat_days:f? median_tat_days:f? p90_tat_days:f? cancelled_cases:i "
        "denied_cases:i pending_cases:i cancellation_rate_pct:f?"
    ),
    "impact_by_outcome.csv": (
        "feature:s cohort:s case_status:s case_count:i mean_tat_hours:f? "
        "median_tat_hours:f? p90_tat_hours:f?"
    ),
    "resource_workload.csv": (
        "resource_id:s event_count:i unique_cases:i unique_activities:i "
        "first_observed:t last_observed:t"
    ),
    "activity_resources.csv": (
        "activity:s event_count:i assigned_events:i unique_resources:i unique_cases:i"
    ),
    "resource_handoffs.csv": (
        "activity:s next_activity:s comparable_transitions:i handoff_count:i comparable_cases:i "
        "handoff_cases:i handoff_rate_pct:f"
    ),
    "handoff_durations.csv": (
        "activity:s next_activity:s is_handoff:b transition_count:i mean_elapsed_hours:f "
        "median_elapsed_hours:f p90_elapsed_hours:f"
    ),
    "conformance/case_conformance.csv": (
        "case_id:s is_fit:b trace_fitness:f missing_tokens:i remaining_tokens:i "
        "consumed_tokens:i produced_tokens:i event_count:i terminal_activity:s "
        "contains_a_complete:b unknown_activities:s? problem_activities:s? variant:s"
    ),
    "conformance/conformance_by_outcome.csv": (
        "terminal_activity:s total_cases:i fitting_cases:i average_fitness:f fitting_rate_pct:f"
    ),
    "conformance/deviation_patterns.csv": (
        "terminal_activity:s variant:s case_count:i mean_fitness:f missing_tokens:i "
        "remaining_tokens:i"
    ),
}

JSON_SCHEMAS = {
    "discovery_summary.json": {
        "snapshot": str,
        **dict.fromkeys(
            (
                "total_events", "total_cases", "unique_activities",
                "unique_lifecycle_transitions", "unique_variants",
                "unique_transitions", "total_transitions",
            ),
            int,
        ),
        "average_events_per_case": (int, float),
    },
    "models/model_summary.json": {
        "snapshot": str,
        "cutoff_utc": str,
        "algorithm": str,
        "activity_projection": str,
        "noise_threshold": (int, float),
        "model_provenance": dict,
        **dict.fromkeys(
            (
                "eligible_completed_cases", "training_cases", "test_cases",
                "excluded_crossing_cases", "excluded_open_cases", "training_events",
                "petri_net_places", "petri_net_transitions", "petri_net_arcs",
                "visible_transitions", "silent_transitions",
            ),
            int,
        ),
    },
    "conformance/conformance_summary.json": {
        "evaluation_split": str,
        "cutoff_utc": str,
        "activity_projection": str,
        **dict.fromkeys(
            (
                "evaluated_cases", "fitting_cases", "non_fitting_cases",
                "total_missing_tokens", "total_remaining_tokens", "total_consumed_tokens",
                "total_produced_tokens", "cases_without_a_complete",
            ),
            int,
        ),
        **dict.fromkeys(
            ("fitting_cases_pct", "average_trace_fitness", "log_fitness", "precision"),
            (int, float),
        ),
    },
}

XML_ROOTS = {
    "application_dfg.svg": "svg",
    "frequency_dfg.svg": "svg",
    "performance_dfg.svg": "svg",
    "lifecycle_dfg.svg": "svg",
    "models/application_bpmn.svg": "svg",
    "models/application_petri_net.svg": "svg",
    "models/application_process_tree.svg": "svg",
    "models/application_petri_net.pnml": "pnml",
    "models/application_process.bpmn": "definitions",
    "models/application_process_tree.ptml": "ptml",
}

REQUIRED_REPORTS = frozenset(CSV_SCHEMAS) | frozenset(JSON_SCHEMAS) | frozenset(XML_ROOTS)

# These two files expose individual identifiers; all reports remain internal by default.
RESTRICTED_REPORTS = frozenset({
    "resource_workload.csv",
    "conformance/case_conformance.csv",
})


def validate_cell(value: str, kind: str) -> None:
    if kind.endswith("?"):
        if value == "":
            return
        kind = kind[:-1]
    if not value:
        raise ValueError("Empty required value")
    if kind == "i" and (not value.isdecimal() or int(value) < 0):
        raise ValueError("Expected a nonnegative integer")
    if kind == "f" and not math.isfinite(float(value)):
        raise ValueError("Expected a finite number")
    if kind == "b" and value not in {"True", "False"}:
        raise ValueError("Expected True or False")
    if kind == "t" and datetime.fromisoformat(value).utcoffset() is None:
        raise ValueError("Expected a timezone-aware timestamp")


def validate_csv(path: Path, schema: str) -> int:
    fields = dict(token.split(":") for token in schema.split())
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != list(fields):
            raise ValueError(f"CSV schema mismatch: {path.name}")
        count = 0
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV row: {path.name}:{reader.line_num}")
            for column, kind in fields.items():
                try:
                    validate_cell(row[column], kind)
                except (TypeError, ValueError) as exc:
                    raise ValueError(
                        f"Invalid {path.name}:{reader.line_num} field {column}"
                    ) from exc
            count += 1
    return count


def validate_json(path: Path, schema: dict) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError(f"Expected JSON object: {path.name}")
    for key, expected in schema.items():
        value = data.get(key)
        if type(value) not in (expected if isinstance(expected, tuple) else (expected,)):
            raise ValueError(f"Invalid {path.name} field {key}")
        if isinstance(value, (int, float)) and (not math.isfinite(value) or value < 0):
            raise ValueError(f"Invalid {path.name} numeric field {key}")
    return data


def validate_report_bundle(output: Path) -> None:
    """Reject missing, additional, malformed or inconsistent artifacts."""
    actual = {
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_file()
    }
    missing = REQUIRED_REPORTS - actual
    extra = actual - REQUIRED_REPORTS
    if missing or extra:
        raise ValueError(f"Report inventory mismatch: missing={sorted(missing)}, extra={sorted(extra)}")

    rows = {
        name: validate_csv(output / name, schema)
        for name, schema in CSV_SCHEMAS.items()
    }
    summaries = {
        name: validate_json(output / name, schema)
        for name, schema in JSON_SCHEMAS.items()
    }
    for name, root in XML_ROOTS.items():
        if ElementTree.parse(output / name).getroot().tag.rsplit("}", 1)[-1] != root:
            raise ValueError(f"Invalid XML root: {name}")

    discovery = summaries["discovery_summary.json"]
    model = summaries["models/model_summary.json"]
    replay = summaries["conformance/conformance_summary.json"]
    if discovery["total_events"] - discovery["total_cases"] != discovery["total_transitions"]:
        raise ValueError("Discovery totals do not reconcile")
    if (
        model["training_cases"] + model["test_cases"] + model["excluded_crossing_cases"]
        != model["eligible_completed_cases"]
    ):
        raise ValueError("Model split totals do not reconcile")
    if (
        replay["evaluated_cases"] != model["test_cases"]
        or replay["fitting_cases"] + replay["non_fitting_cases"] != replay["evaluated_cases"]
        or rows["conformance/case_conformance.csv"] != replay["evaluated_cases"]
        or replay["cutoff_utc"] != model["cutoff_utc"]
        or replay["activity_projection"] != model["activity_projection"]
    ):
        raise ValueError("Conformance totals or evaluation metadata do not reconcile")
