import base64
import copy
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)

from cryptography.hazmat.primitives.serialization import (
    Encoding,
    PublicFormat,
)

from intelligence_v5.certificates.crypto import (
    js_canonical,
    verify_signature,
)


class RealCryptoTests(unittest.TestCase):

    def setUp(self):
        self.private = Ed25519PrivateKey.generate()

        public = self.private.public_key().public_bytes(
            Encoding.Raw,
            PublicFormat.Raw,
        )

        self.trusted = {
            "test-key": base64.b64encode(
                public
            ).decode("ascii"),
        }

        self.payload = {
            "claim_hash": "test-claim",
            "signed_at": "2026-12-27T00:00:00Z",
            "observations_hash": "test-observations",
        }

        signature = self.private.sign(
            js_canonical(self.payload)
        )

        self.snapshot = {
            **self.payload,
            "pubkey_id": "test-key",
            "signature": base64.b64encode(
                signature
            ).decode("ascii"),
        }

    def test_valid_signature(self):
        result = verify_signature(
            self.snapshot,
            self.trusted,
        )

        self.assertTrue(result["verified"])

    def test_modified_payload_rejected(self):
        snapshot = copy.deepcopy(self.snapshot)
        snapshot["claim_hash"] = "modified"

        result = verify_signature(
            snapshot,
            self.trusted,
        )

        self.assertFalse(result["verified"])

    def test_modified_signature_rejected(self):
        snapshot = copy.deepcopy(self.snapshot)

        raw = bytearray(
            base64.b64decode(snapshot["signature"])
        )

        raw[0] ^= 1

        snapshot["signature"] = base64.b64encode(
            bytes(raw)
        ).decode("ascii")

        result = verify_signature(
            snapshot,
            self.trusted,
        )

        self.assertFalse(result["verified"])

    def test_unknown_key_rejected(self):
        result = verify_signature(
            self.snapshot,
            {},
        )

        self.assertFalse(result["verified"])


if __name__ == "__main__":
    unittest.main()
