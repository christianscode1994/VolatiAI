import unittest

from intelligence_v6.schema import (
    classify_snapshot,
    validate_semantic_edge,
)

from intelligence_v6.metadata import (
    relationship_metadata,
    build_metadata_index,
)


class TestSchemaV2(unittest.TestCase):

    def test_historical_classification(self):
        snapshot = {
            "timestamp": "2026-01-01T00:00:00Z",
            "nodes": [],
            "edges": [],
        }

        self.assertEqual(
            classify_snapshot(snapshot),
            "historical_graph_snapshot",
        )

    def test_semantic_weight_not_probability(self):
        metadata = relationship_metadata({
            "source": "copper",
            "target": "manufacturing",
            "relation": "supports",
            "weight": 0.82,
        })

        self.assertFalse(
            metadata["publication"]["verified_eligible"]
        )

        self.assertIn(
            "weight_not_calibrated_probability",
            metadata["uncertainty"]["limitations"],
        )

    def test_verified_claim_rejected(self):
        errors = validate_semantic_edge({
            "source": "a",
            "target": "b",
            "relation": "supports",
            "verified": True,
        })

        self.assertIn(
            "unsupported_verified_claim",
            errors,
        )

    def test_deterministic_metadata(self):
        graph = {
            "nodes": [],
            "edges": [{
                "source": "a",
                "target": "b",
                "relation": "supports",
            }],
        }

        snapshots = [{
            "timestamp": "2026-01-01T00:00:00Z",
            "nodes": [],
            "edges": [],
        }]

        first = build_metadata_index(
            graph,
            snapshots,
        )

        second = build_metadata_index(
            graph,
            snapshots,
        )

        self.assertEqual(
            first["index_hash"],
            second["index_hash"],
        )

    def test_no_fake_evidence_hash(self):
        metadata = relationship_metadata({
            "source": "a",
            "target": "b",
            "relation": "supports",
        })

        self.assertIsNone(
            metadata["evidence"]["observation_hash"]
        )


if __name__ == "__main__":
    unittest.main()
