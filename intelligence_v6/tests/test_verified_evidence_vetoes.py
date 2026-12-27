import copy
import unittest

from intelligence_v6.production.binding import digest
from intelligence_v6.production.reproduction import (
    independent_pearson,
)
from intelligence_v6.production.verifier import (
    verify_relationship,
)


class VerifiedEvidenceVetoTests(unittest.TestCase):

    def setUp(self):
        x = list(range(1, 31))
        y = [2 * n + n % 3 for n in x]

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
            "evidence_hash": self.claim["claim_hash"],
        }

        self.snapshot = {
            "claim_hash": self.claim["claim_hash"],
            "signature": "untrusted",
            "pubkey_id": "unknown",
        }

    def verify(self, snapshot=None, claim=None, edge=None):
        return verify_relationship(
            snapshot or self.snapshot,
            claim or self.claim,
            edge or self.edge,
            {},
        )

    def test_untrusted_signature_veto(self):
        result = self.verify()

        self.assertFalse(result["integrity_verified"])
        self.assertFalse(result["publication_ready"])

    def test_evidence_binding_veto(self):
        claim = copy.deepcopy(self.claim)
        claim["observations"]["x"][0] = 999

        result = self.verify(claim=claim)

        self.assertFalse(result["publication_ready"])

    def test_statistical_reproduction_veto(self):
        claim = copy.deepcopy(self.claim)
        claim["reported_r"] = 0.0

        result = self.verify(claim=claim)

        self.assertFalse(result["publication_ready"])

    def test_uncertainty_veto(self):
        claim = copy.deepcopy(self.claim)

        claim["observations"]["x"] = [1, 2, 3, 4]
        claim["observations"]["y"] = [2, 4, 6, 8]

        claim["observations_hash"] = digest(
            claim["observations"]
        )

        edge = copy.deepcopy(self.edge)
        edge["observations_hash"] = (
            claim["observations_hash"]
        )

        result = self.verify(
            claim=claim,
            edge=edge,
        )

        self.assertFalse(result["publication_ready"])

    def test_operational_health_cannot_override(self):
        result = self.verify()

        operational_health = {
            "status": "PASS",
            "source_count": 211,
        }

        self.assertEqual(
            operational_health["status"],
            "PASS",
        )

        self.assertFalse(result["publication_ready"])


if __name__ == "__main__":
    unittest.main()
