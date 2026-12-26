import base64

from .evidence import canonical


def verify_ed25519(
    payload,
    signature_b64,
    public_key_b64,
):
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 \
            import Ed25519PublicKey
    except ImportError as exc:
        raise RuntimeError(
            "cryptography package required for Ed25519"
        ) from exc

    signature = base64.b64decode(
        signature_b64,
        validate=True,
    )

    public_key = base64.b64decode(
        public_key_b64,
        validate=True,
    )

    if len(signature) != 64:
        raise ValueError("Invalid signature length")

    if len(public_key) != 32:
        raise ValueError("Invalid public key length")

    key = Ed25519PublicKey.from_public_bytes(public_key)

    key.verify(signature, canonical(payload))

    return True
