"""Bind a discovered process model to its exact inputs and case partition."""

import hashlib
import json
from pathlib import Path

from aiml.process_mining.manifest import describe_file, snapshot_manifest

PROVENANCE_VERSION = 1
PETRI_NET_FILENAME = "application_petri_net.pnml"


def case_ids_sha256(case_ids: set[str]) -> str:
    """Hash the canonical case membership, independent of set iteration order."""
    encoded = json.dumps(
        sorted(case_ids), ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_model_provenance(
    snapshot: Path,
    model_dir: Path,
    inputs: dict,
    train_ids: set[str],
    test_ids: set[str],
) -> dict:
    if snapshot_manifest(snapshot) != inputs:
        raise RuntimeError("Input snapshot changed during model discovery.")
    if train_ids & test_ids:
        raise ValueError("Training and test cases overlap.")
    return {
        "version": PROVENANCE_VERSION,
        "input_files": inputs,
        "train_case_ids_sha256": case_ids_sha256(train_ids),
        "test_case_ids_sha256": case_ids_sha256(test_ids),
        "petri_net": describe_file(model_dir / PETRI_NET_FILENAME),
    }


def verify_model_provenance(
    snapshot: Path,
    model_dir: Path,
    metadata: dict,
    train_ids: set[str],
    test_ids: set[str],
) -> None:
    """Reject stale, changed or unversioned models before replay."""
    provenance = metadata.get("model_provenance")
    if not isinstance(provenance, dict) or provenance.get("version") != PROVENANCE_VERSION:
        raise ValueError(
            "Missing or unsupported model provenance. Regenerate the process model."
        )

    if snapshot_manifest(snapshot) != provenance.get("input_files"):
        raise ValueError("Snapshot checksum does not match model provenance.")

    if (
        train_ids & test_ids
        or case_ids_sha256(train_ids) != provenance.get("train_case_ids_sha256")
        or case_ids_sha256(test_ids) != provenance.get("test_case_ids_sha256")
    ):
        raise ValueError("Case membership does not match model provenance.")

    if describe_file(model_dir / PETRI_NET_FILENAME) != provenance.get("petri_net"):
        raise ValueError("Petri net checksum does not match model provenance.")
