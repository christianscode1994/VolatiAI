import base64
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from cryptography.hazmat.primitives.serialization import (
    Encoding,
    PublicFormat,
)

from intelligence_core.trust.attestation import (
    canonical_bytes,
    attestation_payload,
)

from intelligence_core.trust.verify import (
    verify_attestation,
)


TIME = "2026-12-29T12:00:00Z"


def fixture():
    private = Ed25519PrivateKey.generate()

    public = private.public_key().public_bytes(
        Encoding.Raw,
        PublicFormat.Raw,
    )

    registry = {
        "version": 1,
        "publishers": {
            "volatiai": {
                "capabilities": [
                    "publish_evidence"
                ]
            }
        },
        "keys": {
            "key-1": {
                "publisher": "volatiai",
                "public_key":
                    base64.b64encode(
                        public
                    ).decode(),
                "valid_from":
                    "2026-01-01T00:00:00Z",
                "valid_until":
                    "2027-01-01T00:00:00Z",
                "revoked_at": None,
            }
        }
    }

    artifact = b"verified evidence"

    payload = attestation_payload(
        artifact,
        "volatiai",
        "key-1",
        TIME,
    )

    signature = private.sign(
        canonical_bytes(payload)
    )

    attestation = {
        "payload": payload,
        "signature":
            base64.b64encode(
                signature
            ).decode(),
    }

    return artifact, attestation, registry, private


class TrustTests(unittest.TestCase):

    def test_valid_attestation(self):
        artifact, attestation, registry, _ = fixture()

        result = verify_attestation(
            artifact,
            attestation,
            registry,
        )

        self.assertTrue(
            result["verified"]
        )

    def test_modified_artifact_rejected(self):
        artifact, attestation, registry, _ = fixture()

        with self.assertRaises(ValueError):
            verify_attestation(
                artifact + b"tampered",
                attestation,
                registry,
            )

    def test_revoked_key_rejected(self):
        artifact, attestation, registry, _ = fixture()

        registry["keys"][
            "key-1"
        ]["revoked_at"] = (
            "2026-12-01T00:00:00Z"
        )

        with self.assertRaises(
            PermissionError
        ):
            verify_attestation(
                artifact,
                attestation,
                registry,
            )

    def test_missing_parent_rejected(self):
        artifact, attestation, registry, _ = fixture()

        attestation["payload"]["parents"] = ["missing"]

        with self.assertRaises(ValueError):
            verify_attestation(
                artifact,
                attestation,
                registry,
                known_parents=set(),
            )

if __name__ == "__main__":
    unittest.main()
