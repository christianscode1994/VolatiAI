"""Test-only cryptographic contract checks."""

import unittest

from intelligence_v5.certificates.crypto import (
    verify_signature,
)


class CryptoContractTests(unittest.TestCase):

    def test_unknown_key_rejected(self):
        snapshot = {
            "claim_hash": "test",
            "signature": "invalid",
            "pubkey_id": "unknown",
        }

        result = verify_signature(
            snapshot,
            {},
        )

        self.assertFalse(result.get("verified"))

    def test_unsigned_snapshot_rejected(self):
        result = verify_signature(
            {"claim_hash": "test"},
            {},
        )

        self.assertFalse(result.get("verified"))


if __name__ == "__main__":
    unittest.main()
