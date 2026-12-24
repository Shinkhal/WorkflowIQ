import hashlib
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path


def file_sha256(path: Path) -> str:
    """Calculate a checksum without loading the whole file into memory."""

    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def describe_file(path: Path) -> dict:
    return {
        "size_bytes": path.stat().st_size,
        "sha256": file_sha256(path),
    }


def snapshot_manifest(snapshot: Path) -> dict:
    """Record the identity of the pipeline's input tables."""

    filenames = (
        "clean_events.parquet",
        "prediction_events.parquet",
        "case_summary.parquet",
    )

    return {
        filename: describe_file(snapshot / filename)
        for filename in filenames
    }


def write_manifest(
    snapshot: Path,
    output: Path,
    inputs: dict,
    min_cases: int,
    noise_threshold: float,
    report_contract_version: str | None = None,
):
    """Record report provenance before publication."""

    if snapshot_manifest(snapshot) != inputs:
        raise RuntimeError(
            "Input snapshot changed during pipeline execution."
        )

    outputs = {
        path.relative_to(output).as_posix(): describe_file(path)
        for path in sorted(output.rglob("*"))
        if path.is_file()
        and path.name != "run_manifest.json"
    }

    manifest = {
        "manifest_version": "1.0",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "snapshot_name": snapshot.name,
        "input_files": inputs,
        "configuration": {
            "min_cases": min_cases,
            "noise_threshold": noise_threshold,
        },
        "software_versions": {
            "python": platform.python_version(),
            "pandas": version("pandas"),
            "numpy": version("numpy"),
            "pm4py": version("pm4py"),
            "pyarrow": version("pyarrow"),
        },
        "source_files": {
            path.name: describe_file(path)
            for path in sorted(Path(__file__).parent.glob("*.py"))
        },
        "output_file_count": len(outputs),
        "output_files": outputs,
    }

    if report_contract_version is not None:
        manifest["report_contract_version"] = report_contract_version

    (output / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )
