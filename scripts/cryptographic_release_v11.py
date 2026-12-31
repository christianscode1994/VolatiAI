#!/usr/bin/env python3
"""VolatiAI v11 cryptographic release verification."""

import base64
import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def valid_digest(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(c in "0123456789abcdef" for c in value)
    )

def parse_time(value):
    if not isinstance(value, str):
        raise ValueError("Invalid timestamp")

    result = datetime.datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        raise ValueError("Timezone required")

    return result.astimezone(
        datetime.timezone.utc
    )

def verify_release(
    approval,
    keyring,
    revocations,
    expected_source,
    expected_evidence,
    now=None,
):
    """Verify a signed release against independent trust inputs."""

    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PublicKey,
    )

    if now is None:
        now = datetime.datetime.now(
            datetime.timezone.utc
        )

    if not isinstance(approval, dict):
        raise ValueError("Missing approval")

    payload = approval.get("payload")
    signature = approval.get("signature")

    if not isinstance(payload, dict):
        raise ValueError("Missing signed payload")

    required = [
        "sourceDigest",
        "evidenceDigest",
        "artifactDigest",
        "workerName",
        "scope",
        "keyId",
        "approvedAt",
    ]

    for field in required:
        if not isinstance(payload.get(field), str):
            raise ValueError(f"Missing field: {field}")

        if not payload[field]:
            raise ValueError(f"Empty field: {field}")

    for field in [
        "sourceDigest",
        "evidenceDigest",
        "artifactDigest",
    ]:
        if not valid_digest(payload[field]):
            raise ValueError(f"Invalid digest: {field}")

    if payload["sourceDigest"] != expected_source:
        raise ValueError("Source digest mismatch")

    if payload["evidenceDigest"] != expected_evidence:
        raise ValueError("Evidence digest mismatch")

    if not isinstance(keyring, dict):
        raise ValueError("Invalid trusted keyring")

    key = keyring.get(payload["keyId"])

    if not isinstance(key, dict):
        raise ValueError("Unknown signing key")

    approved_at = parse_time(payload["approvedAt"])

    if approved_at > now:
        raise ValueError("Future approval")

    not_before = parse_time(key["notBefore"])
    not_after = parse_time(key["notAfter"])

    if not (
        not_before <= approved_at <= not_after
    ):
        raise ValueError("Key invalid at approval time")

    if not (
        not_before <= now <= not_after
    ):
        raise ValueError("Signing key no longer active")

    if not isinstance(revocations, list):
        raise ValueError("Invalid revocation registry")

    for item in revocations:
        if not isinstance(item, dict):
            raise ValueError("Malformed revocation")

        if item.get("keyId") == payload["keyId"]:
            raise ValueError("Signing key revoked")

    if not isinstance(signature, str):
        raise ValueError("Missing signature")

    public_key = Ed25519PublicKey.from_public_bytes(
        base64.b64decode(
            key["publicKeyBase64"],
            validate=True,
        )
    )

    public_key.verify(
        base64.b64decode(
            signature,
            validate=True,
        ),
        canonical(payload),
    )

    return {
        "verified": True,
        "keyId": payload["keyId"],
        "sourceDigest": payload["sourceDigest"],
        "evidenceDigest": payload["evidenceDigest"],
        "artifactDigest": payload["artifactDigest"],
        "workerName": payload["workerName"],
        "scope": payload["scope"],
    }

def canonical_source():
    from release_authority_v109 import source_manifest
    return source_manifest()

def main():
    manifest = canonical_source()

    print(json.dumps({
        "schemaVersion": "volatiai-v11-source",
        "sourceDigest": manifest["sourceDigest"],
        "fileCount": manifest["fileCount"],
        "cryptographicApprovalVerified": False,
        "deploymentVerified": False,
        "runtimeVerified": False,
    }, indent=2))

if __name__ == "__main__":
    main()
