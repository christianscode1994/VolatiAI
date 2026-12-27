import copy
import unittest

from intelligence_v6.integration.audit import audit


class IntegrationAuditTests(unittest.TestCase):

    def setUp(self):
        hashes = [
            f"{i:064x}"
            for i in range(7)
        ]

        self.metadata = {
            "relationship_count": 211,
            "relationships": [{} for _ in range(211)],
            "snapshot_hashes": hashes,
            "observation_count": 0,
            "observations": [],
            "transition_count": 0,
            "transitions": [],
            "metadata_hash": "test",
        }

        self.health = {
            "source_count": 211,
            "sources": [{} for _ in range(211)],
            "snapshot_hashes": list(hashes),
        }

        self.gate = {
            "metadata_hash": "test",
            "historical_snapshot_count": 7,
            "semantic": {"status": "PASS"},
            "source_metadata_integrity": {
                "ok": True,
                "errors": [],
            },
            "verified_intelligence": {
                "status": "BLOCKED"
            },
        }

    def test_consistent_artifacts(self):
        result = audit(
            self.metadata,
            self.health,
            self.gate,
        )

        self.assertTrue(result["passed"])

        self.assertEqual(
            result["verified_intelligence_status"],
            "BLOCKED",
        )

    def test_snapshot_tampering(self):
        health = copy.deepcopy(self.health)
        health["snapshot_hashes"][0] = "f" * 64

        result = audit(
            self.metadata,
            health,
            self.gate,
        )

        self.assertFalse(result["passed"])

        self.assertIn(
            "snapshot_hash_binding_mismatch",
            result["errors"],
        )

    def test_distinct_metadata_identities(self):
        gate = copy.deepcopy(self.gate)

        gate["metadata_hash"] = "semantic-hash"

        result = audit(
            self.metadata,
            self.health,
            gate,
        )

        self.assertTrue(result["passed"])

    def test_missing_semantic_hash(self):
        gate = copy.deepcopy(self.gate)
        gate.pop("metadata_hash")

        result = audit(
            self.metadata,
            self.health,
            gate,
        )

        self.assertFalse(result["passed"])

    def test_semantic_gate_fail_closed(self):
        gate = copy.deepcopy(self.gate)
        gate["semantic"]["status"] = "FAIL"

        result = audit(
            self.metadata,
            self.health,
            gate,
        )

        self.assertFalse(result["passed"])


if __name__ == "__main__":
    unittest.main()
