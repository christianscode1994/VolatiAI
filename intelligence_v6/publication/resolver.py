"""Resolve V6 artifacts through verified active release."""

import json
from pathlib import Path

from .transaction import active_release


ALLOWED = {
    "metadata.json",
    "source_health_report.json",
    "release_gate_v2_extended.json",
}


def resolve_artifact(
    artifact,
    destination="data/v6-publications",
):
    if artifact not in ALLOWED:
        raise ValueError("Unsupported artifact")

    release = active_release(destination)

    from .baseline import verify_baseline
    from .identity import baseline_identity

    trusted = verify_baseline(
        "config/v6/trusted_baseline.json"
    )

    metadata = json.loads(
        (release / "metadata.json").read_text()
    )

    actual = baseline_identity(metadata)

    expected = {
        "relationships": trusted["relationships"],
        "snapshot_hashes": trusted["snapshot_hashes"],
    }

    if actual != expected:
        raise ValueError(
            "Active release violates trusted baseline"
        )

    return release / artifact


def load_artifact(
    artifact,
    destination="data/v6-publications",
):
    path = resolve_artifact(
        artifact,
        destination,
    )

    return json.loads(
        Path(path).read_text(encoding="utf-8")
    )
