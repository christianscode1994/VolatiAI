"""Read-only V6 cross-artifact integrity auditor."""

import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sha256(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def normalized_hashes(value):
    """Normalize only explicitly represented hash identifiers."""

    result = []

    for item in value:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            for key in ("sha256", "hash", "snapshot_hash"):
                if key in item:
                    result.append(item[key])
                    break
            else:
                raise ValueError(
                    "Snapshot entry lacks a hash identifier"
                )
        else:
            raise ValueError("Unsupported snapshot hash entry")

    return result


def audit(metadata, health, gate):
    errors = []

    relationships = metadata.get("relationships", [])
    sources = health.get("sources", [])

    if metadata.get("relationship_count") != len(relationships):
        errors.append("relationship_count_mismatch")

    if len(relationships) != 211:
        errors.append("unexpected_relationship_count")

    if health.get("source_count") != len(sources):
        errors.append("source_count_mismatch")

    if len(sources) != 211:
        errors.append("unexpected_source_count")

    mh = normalized_hashes(
        metadata.get("snapshot_hashes", [])
    )

    hh = normalized_hashes(
        health.get("snapshot_hashes", [])
    )

    if len(mh) != 7:
        errors.append("metadata_snapshot_count")

    if len(hh) != 7:
        errors.append("health_snapshot_count")

    if mh != hh:
        errors.append("snapshot_hash_binding_mismatch")

    if len(set(mh)) != len(mh):
        errors.append("duplicate_snapshot_hash")

    if metadata.get("observation_count") != len(
        metadata.get("observations", [])
    ):
        errors.append("observation_count_mismatch")

    if metadata.get("transition_count") != len(
        metadata.get("transitions", [])
    ):
        errors.append("transition_count_mismatch")

    # The semantic gate and source-state publisher use
    # distinct metadata identities.
    #
    # Never compare their hashes as interchangeable values.
    # Source metadata is independently verified by
    # verify_metadata_integrity() in audit_files().

    if not isinstance(gate.get("metadata_hash"), str):
        errors.append("semantic_metadata_hash_missing")

    if gate.get("historical_snapshot_count") != len(mh):
        errors.append("release_gate_snapshot_count_mismatch")

    semantic = gate.get("semantic", {})

    if semantic.get("status") != "PASS":
        errors.append("semantic_gate_not_passed")

    integrity = gate.get("source_metadata_integrity", {})

    if integrity.get("ok") is not True:
        errors.append("source_metadata_integrity_not_passed")

    if integrity.get("errors"):
        errors.append("source_metadata_integrity_errors")

    return {
        "schema": "volatiai.v6.cross-artifact-audit.v1",
        "passed": not errors,
        "errors": sorted(set(errors)),
        "relationship_count": len(relationships),
        "source_count": len(sources),
        "snapshot_count": len(mh),
        "observation_count": len(
            metadata.get("observations", [])
        ),
        "transition_count": len(
            metadata.get("transitions", [])
        ),
        "verified_intelligence_status": gate.get(
            "verified_intelligence", {}
        ).get("status", "UNKNOWN"),
    }


def audit_files(
    metadata_path,
    health_path,
    gate_path,
):
    from intelligence_v6.source_metadata.publisher import (
        verify_metadata_integrity,
    )

    ok, errors = verify_metadata_integrity(
        metadata_path,
        health_path,
    )

    result = audit(
        load(metadata_path),
        load(health_path),
        load(gate_path),
    )

    if not ok:
        result["errors"] = sorted(
            set(result["errors"] + errors)
        )
        result["passed"] = False

    return result
