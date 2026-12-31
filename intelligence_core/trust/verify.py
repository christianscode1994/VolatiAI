import base64

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PublicKey,
)

from .attestation import (
    canonical_bytes,
    artifact_hash,
)

from .registry import (
    key_authorized,
    validate_registry,
)


def verify_attestation(
    artifact,
    attestation,
    registry,
    known_parents=None,
):
    # fail-closed: declared parents require an explicit trusted parent set
    _payload = attestation.get('payload') if isinstance(attestation, dict) else getattr(attestation, 'payload', None)
    _parents = _payload.get('parents') if isinstance(_payload, dict) else getattr(_payload, 'parents', None)
    if _parents and known_parents is None:
        raise ValueError('attestation declares parents but known_parents is None')
    validate_registry(registry)

    payload = attestation["payload"]
    signature = attestation["signature"]

    if payload.get("version") != 1:
        raise ValueError(
            "Unsupported attestation version"
        )

    if payload.get(
        "artifact_sha256"
    ) != artifact_hash(artifact):
        raise ValueError(
            "Artifact hash mismatch"
        )

    publisher = payload["publisher"]
    key_id = payload["key_id"]

    if not key_authorized(
        registry,
        publisher,
        key_id,
        payload["published_at"],
        payload["capability"],
    ):
        raise PermissionError(
            "Publisher key unauthorized"
        )

    parents = payload.get("parents", [])

    if not isinstance(parents, list):
        raise ValueError(
            "Invalid parent references"
        )

    if known_parents is not None:
        missing = [
            parent
            for parent in parents
            if parent not in known_parents
        ]

        if missing:
            raise ValueError(
                "Unresolved parent evidence"
            )

    key_record = registry[
        "keys"
    ][key_id]

    public_bytes = base64.b64decode(
        key_record["public_key"]
    )

    public_key = (
        Ed25519PublicKey.from_public_bytes(
            public_bytes
        )
    )

    public_key.verify(
        base64.b64decode(signature),
        canonical_bytes(payload),
    )

    return {
        "verified": True,
        "publisher": publisher,
        "key_id": key_id,
        "artifact_sha256":
            payload["artifact_sha256"],
    }
