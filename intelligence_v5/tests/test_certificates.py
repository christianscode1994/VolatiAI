import unittest

from intelligence_v5.certificates.crypto import (
    verify_chain,
    verify_signature,
)

from intelligence_v5.certificates.statistics import (
    verify_statistics,
)

from intelligence_v5.certificates.quality import (
    assess_quality,
)


class TestCertificates(unittest.TestCase):

    def test_untrusted_key_rejected(self):
        result = verify_signature(
            {
                "pubkey_id": "unknown",
                "signature": "invalid",
            },
            {},
        )

        self.assertFalse(result["verified"])

    def test_empty_chain_rejected(self):
        result = verify_chain([])

        self.assertFalse(result["verified"])

    def test_invalid_genesis_rejected(self):
        result = verify_chain([
            {"prev_hash": "invalid"}
        ])

        self.assertFalse(result["verified"])

    def test_unsupported_statistics(self):
        result = verify_statistics({
            "method": "unknown_method"
        })

        self.assertEqual(
            result["status"],
            "unsupported",
        )

    def test_quality_limitations(self):
        result = assess_quality({
            "source": "a",
            "target": "b",
        })

        self.assertEqual(
            result["status"],
            "limited",
        )


if __name__ == "__main__":
    unittest.main()
