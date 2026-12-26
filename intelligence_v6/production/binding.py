import hashlib
import json


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def verify_binding(snapshot, claim, edge):
    errors = []

    observations = claim.get("observations")

    if not isinstance(observations, dict):
        errors.append("missing_observations")
        observations = {}

    expected_observations_hash = digest(observations)

    if claim.get("observations_hash") != expected_observations_hash:
        errors.append("observation_hash_mismatch")

    if edge.get("observations_hash") != expected_observations_hash:
        errors.append("edge_observation_mismatch")

    if edge.get("evidence_hash") != claim.get("claim_hash"):
        errors.append("edge_evidence_mismatch")

    if snapshot.get("claim_hash") != claim.get("claim_hash"):
        errors.append("snapshot_claim_mismatch")

    if not snapshot.get("signature"):
        errors.append("unsigned_snapshot")

    return {
        "verified": not errors,
        "errors": errors,
        "observations_hash": expected_observations_hash,
    }
