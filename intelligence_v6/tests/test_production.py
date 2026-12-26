import copy
import unittest

from intelligence_v6.production.binding import (
    digest,
    verify_binding,
)

from intelligence_v6.production.reproduction import (
    reproduce_claim,
)

from intelligence_v6.production.verifier import (
    verify_relationship,
)


class TestProduction(unittest.TestCase):

    def setUp(self):
        x = list(range(1, 31))
        y = [2 * n + n % 3 for n in x]

        from intelligence_v6.production.reproduction import (
            independent_pearson,
        )

        observations = {
            "x": x,
            "y": y,
        }

        self.claim = {
            "algorithm": "pearson-r-v1",
            "observations": observations,
            "observations_hash": digest(observations),
            "reported_r": independent_pearson(x, y),
            "claim_hash": "test-claim",
        }

        self.edge = {
            "source": "a",
            "target": "b",
            "observations_hash":
                self.claim["observations_hash"],
            "evidence_hash": "test-claim",
        }

        self.snapshot = {
            "claim_hash": "test-claim",
            "signature": "untrusted",
            "pubkey_id": "unknown",
        }

    def test_binding(self):
        result = verify_binding(
            self.snapshot,
            self.claim,
            self.edge,
        )

        self.assertTrue(result["verified"])

    def test_observation_tampering(self):
        modified = copy.deepcopy(self.claim)

        modified["observations"]["x"][0] = 999

        result = verify_binding(
            self.snapshot,
            modified,
            self.edge,
        )

        self.assertFalse(result["verified"])

    def test_statistics_reproduced(self):
        result = reproduce_claim(self.claim)

        self.assertEqual(
            result["status"],
            "reproduced",
        )

    def test_untrusted_signature_blocks(self):
        result = verify_relationship(
            self.snapshot,
            self.claim,
            self.edge,
            {},
        )

        self.assertFalse(
            result["integrity_verified"]
        )

        self.assertFalse(
            result["publication_ready"]
        )


if __name__ == "__main__":
    unittest.main()
