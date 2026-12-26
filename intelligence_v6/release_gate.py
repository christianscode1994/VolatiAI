import hashlib
import json
from pathlib import Path

from intelligence_v6.reliability.metadata import (
    canonical,
    validate_metadata,
)


ARTIFACTS = [
    "data/graph_snapshot.json",
    "data/graph/evidence_graph.json",
    "data/graph_backtest.json",
    "data/graph_enriched.json",
]


def evaluate_release(metadata=None):
    blockers = []
    incomplete = []
    artifacts = {}

    for name in ARTIFACTS:
        path = Path(name)

        if not path.exists():
            incomplete.append(f"missing_artifact:{name}")
            continue

        try:
            data = json.loads(path.read_text())

            artifacts[name] = hashlib.sha256(
                canonical(data)
            ).hexdigest()

        except (ValueError, OSError):
            blockers.append(
                f"invalid_artifact:{name}"
            )

    if metadata is None:
        incomplete.append("metadata_not_supplied")
    else:
        blockers.extend(
            validate_metadata(metadata)
        )

    # Production evidence binding has not yet been
    # demonstrated by the current integration.
    incomplete.append(
        "production_evidence_binding_unverified"
    )

    incomplete.append(
        "trusted_signature_verification_unverified"
    )

    incomplete.append(
        "v4_statistical_reproduction_unverified"
    )

    if blockers:
        status = "BLOCKED"
    elif incomplete:
        status = "INCOMPLETE"
    else:
        status = "PASS"

    manifest = {
        "schema": "volatiai-release-manifest-v1",
        "status": status,
        "artifacts": artifacts,
        "blockers": sorted(set(blockers)),
        "incomplete": sorted(set(incomplete)),
        "publication_allowed": status == "PASS",
    }

    manifest["manifest_hash"] = hashlib.sha256(
        canonical(manifest)
    ).hexdigest()

    return manifest


def main():
    print(json.dumps(
        evaluate_release(),
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
