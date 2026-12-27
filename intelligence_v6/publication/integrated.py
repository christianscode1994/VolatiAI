from intelligence_v6.publication.identity import baseline_identity
"""Integrated V6 candidate generation and publication."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from intelligence_v6.integration.audit import audit_files
from intelligence_v6.publication.transaction import (
    active_release,
    publish,
)


ARTIFACTS = (
    "metadata.json",
    "source_health_report.json",
    "release_gate_v2_extended.json",
)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run(*args):
    subprocess.run(
        [sys.executable, *args],
        check=True,
    )


def verify_baseline(candidate, baseline):
    expected = baseline_identity(read_json(baseline))
    actual = baseline_identity(read_json(candidate))

    if expected != actual:
        raise ValueError(
            "Candidate differs from trusted baseline"
        )


def generate_candidate(
    snapshot,
    baseline,
    destination,
):
    snapshot = Path(snapshot)
    baseline = Path(baseline)
    destination = Path(destination)

    if not snapshot.is_file():
        raise FileNotFoundError(snapshot)

    if not baseline.is_file():
        raise FileNotFoundError(baseline)

    with tempfile.TemporaryDirectory(
        prefix="volatiai-v6-candidate-"
    ) as directory:

        candidate = Path(directory)

        run(
            "-m",
            "intelligence_v6.source_metadata.publisher",
            "--snapshots",
            str(snapshot.resolve()),
            "--out",
            str(candidate),
        )

        from intelligence_v6.publication.baseline import (
            verify_baseline as verify_trusted_baseline,
        )

        trusted = verify_trusted_baseline(
            "config/v6/trusted_baseline.json"
        )

        actual = baseline_identity(
            read_json(candidate / "metadata.json")
        )

        expected = {
            "relationships": trusted["relationships"],
            "snapshot_hashes": trusted["snapshot_hashes"],
        }

        if actual != expected:
            raise ValueError(
                "Candidate violates Git-pinned trusted baseline"
            )

        run(
            "-m",
            "intelligence_v6.release_gate_v2_extended",
            "--require-source-metadata",
            "--metadata",
            str(candidate / "metadata.json"),
            "--report",
            str(candidate / "source_health_report.json"),
            "--out",
            str(candidate / "release_gate_v2_extended.json"),
        )

        result = audit_files(
            candidate / "metadata.json",
            candidate / "source_health_report.json",
            candidate / "release_gate_v2_extended.json",
        )

        if not result["passed"]:
            raise ValueError(
                f"Candidate audit failed: {result['errors']}"
            )

        release_id = publish(
            candidate,
            destination,
        )

        return release_id


def resolve(destination, artifact):
    if artifact not in ARTIFACTS:
        raise ValueError("Unsupported artifact")

    release = active_release(destination)

    return release / artifact
