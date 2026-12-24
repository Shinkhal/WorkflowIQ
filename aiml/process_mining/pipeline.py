import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from aiml.process_mining.discovery import DEFAULT_SNAPSHOT
from aiml.process_mining.manifest import (
    snapshot_manifest,
    write_manifest,
)
from aiml.process_mining.report_contract import (
    REPORT_CONTRACT_VERSION,
    validate_report_bundle,
)

REQUIRED_FILES = (
    "clean_events.parquet",
    "prediction_events.parquet",
    "case_summary.parquet",
)


def validate_inputs(snapshot: Path, output: Path):
    """Validate prerequisites before executing the pipeline."""

    for filename in REQUIRED_FILES:
        if not (snapshot / filename).is_file():
            raise FileNotFoundError(
                f"Missing snapshot file: {filename}"
            )

    if shutil.which("dot") is None:
        raise RuntimeError("Graphviz is not available in PATH.")

    if output.exists():
        raise FileExistsError(
            f"Output already exists: {output}"
        )


def run_module(module: str, *args: str):
    """Execute a process mining module using the active interpreter."""

    print(f"\n========== RUNNING {module.upper()} ==========", flush=True)

    subprocess.run(
        [
            sys.executable,
            "-m",
            f"aiml.process_mining.{module}",
            *args,
        ],
        check=True,
    )


def run_pipeline(
    snapshot: Path,
    output: Path,
    min_cases: int = 100,
    noise_threshold: float = 0.1,
):
    """Generate and publish a complete process mining report."""

    snapshot = snapshot.resolve()
    output = output.resolve()

    validate_inputs(snapshot, output)
    inputs = snapshot_manifest(snapshot)
    output.parent.mkdir(parents=True, exist_ok=True)

    # Keep incomplete reports separate from published reports.
    with tempfile.TemporaryDirectory(
        prefix=".process-mining-",
        dir=output.parent,
    ) as temporary:

        staging = Path(temporary) / "reports"
        staging.mkdir()

        models = staging / "models"
        conformance = staging / "conformance"

        common = (
            "--snapshot",
            str(snapshot),
            "--output",
            str(staging),
        )

        run_module("discovery", *common)

        run_module("visualization", *common)

        run_module(
            "diagnosis",
            *common,
            "--min-cases",
            str(min_cases),
        )

        run_module("impact_analysis", *common)

        run_module("resource_analysis", *common)

        run_module(
            "structured_discovery",
            "--snapshot",
            str(snapshot),
            "--output",
            str(models),
            "--noise-threshold",
            str(noise_threshold),
        )

        run_module(
            "conformance",
            "--snapshot",
            str(snapshot),
            "--model-dir",
            str(models),
            "--output",
            str(conformance),
        )

        if output.exists():
            raise FileExistsError(
                f"Output already exists: {output}"
            )

        validate_report_bundle(staging)

        # Publish only after all modules complete successfully.
        write_manifest(
            snapshot=snapshot,
            output=staging,
            inputs=inputs,
            min_cases=min_cases,
            noise_threshold=noise_threshold,
            report_contract_version=REPORT_CONTRACT_VERSION,
        )
        staging.rename(output)

    print("\n========== PIPELINE COMPLETED ==========")
    print(f"Reports published to: {output}")


def main():
    parser = argparse.ArgumentParser(
        description="WorkflowIQ process mining pipeline"
    )

    parser.add_argument(
        "--snapshot",
        type=Path,
        default=DEFAULT_SNAPSHOT,
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--min-cases",
        type=int,
        default=100,
    )

    parser.add_argument(
        "--noise-threshold",
        type=float,
        default=0.1,
    )

    args = parser.parse_args()

    if args.min_cases < 1:
        parser.error("--min-cases must be positive")

    if not 0 <= args.noise_threshold < 1:
        parser.error("--noise-threshold must be in [0, 1)")

    run_pipeline(
        snapshot=args.snapshot,
        output=args.output,
        min_cases=args.min_cases,
        noise_threshold=args.noise_threshold,
    )


if __name__ == "__main__":
    main()
