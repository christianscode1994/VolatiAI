from hashlib import sha256
import json


def canonical_bytes(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def artifact_hash(data):
    return sha256(data).hexdigest()


def attestation_payload(
    artifact,
    publisher,
    key_id,
    timestamp,
    parents=(),
):
    return {
        "version": 1,
        "artifact_sha256":
            artifact_hash(artifact),
        "publisher": publisher,
        "key_id": key_id,
        "published_at": timestamp,
        "parents": list(parents),
        "capability": "publish_evidence",
    }
