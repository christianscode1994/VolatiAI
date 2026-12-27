"""Fail-closed V6 consumer gateway."""

import json
from pathlib import Path

from intelligence_v6.publication.transaction import active_release
from intelligence_v6.publication.security import verify_release_baseline
from intelligence_v6.integration.audit import audit_files


ARTIFACTS = {
    "metadata": "metadata.json",
    "health": "source_health_report.json",
    "gate": "release_gate_v2_extended.json",
}


def resolve_release(destination="data/v6-publications"):
    release = active_release(destination)
    verify_release_baseline(release)

    result = audit_files(
        release / ARTIFACTS["metadata"],
        release / ARTIFACTS["health"],
        release / ARTIFACTS["gate"],
    )

    if not result["passed"]:
        raise ValueError(
            f"Active release audit failed: {result['errors']}"
        )

    from .semantic import verify_semantic_gate

    gate = json.loads(
        (release / ARTIFACTS["gate"]).read_text(
            encoding="utf-8"
        )
    )

    verify_semantic_gate(gate)

    return release


def load(
    artifact,
    destination="data/v6-publications",
    legacy=False,
):
    if artifact not in ARTIFACTS:
        raise ValueError("Unsupported artifact")

    if legacy:
        path = Path("data") / ARTIFACTS[artifact]
    else:
        path = resolve_release(destination) / ARTIFACTS[artifact]

    return json.loads(path.read_text(encoding="utf-8"))
