import base64
import hashlib
import json
import subprocess


def js_canonical(value):
    script = r'''
import { canonicalize } from "./workers/sector-slow/src/signing.js";

let input = "";
for await (const chunk of process.stdin) input += chunk;

process.stdout.write(canonicalize(JSON.parse(input)));
'''

    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps(value, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=True,
    )

    return result.stdout.encode("utf-8")


def sha256(value):
    return hashlib.sha256(js_canonical(value)).hexdigest()


def verify_signature(snapshot, trusted_keys):
    key_id = snapshot.get("pubkey_id")

    if key_id not in trusted_keys:
        return {
            "verified": False,
            "reason": "untrusted_key",
        }

    signature = snapshot.get("signature")

    if not signature:
        return {
            "verified": False,
            "reason": "missing_signature",
        }

    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 \
            import Ed25519PublicKey

        payload = {
            k: v
            for k, v in snapshot.items()
            if k not in ("signature", "pubkey_id")
        }

        public_key = base64.b64decode(
            trusted_keys[key_id],
            validate=True,
        )

        signature_bytes = base64.b64decode(
            signature,
            validate=True,
        )

        if len(public_key) != 32:
            raise ValueError("Invalid public key")

        if len(signature_bytes) != 64:
            raise ValueError("Invalid signature")

        verifier = Ed25519PublicKey.from_public_bytes(
            public_key
        )

        verifier.verify(
            signature_bytes,
            js_canonical(payload),
        )

        return {
            "verified": True,
            "key_id": key_id,
        }

    except Exception as exc:
        return {
            "verified": False,
            "reason": type(exc).__name__,
        }


def verify_chain(snapshots, anchor=None):
    if not snapshots:
        return {
            "verified": False,
            "reason": "empty_chain",
        }

    first = snapshots[0].get("prev_hash")

    if anchor is None:
        if first is not None:
            return {
                "verified": False,
                "reason": "invalid_genesis",
            }
    elif first != anchor:
        return {
            "verified": False,
            "reason": "anchor_mismatch",
        }

    for index in range(1, len(snapshots)):
        expected = "sha256:" + sha256(
            snapshots[index - 1]
        )

        if snapshots[index].get("prev_hash") != expected:
            return {
                "verified": False,
                "reason": "broken_chain",
                "index": index,
            }

    return {
        "verified": True,
        "length": len(snapshots),
    }
