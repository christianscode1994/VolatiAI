import copy
import unittest

from intelligence_v6.consumers.semantic_reconstruction import (
    reconstruct,
    verify_gate_binding,
)


class SemanticReconstructionTests(unittest.TestCase):

    def setUp(self):
        self.graph = {
            "nodes": {
                "a": 1,
                "b": 2,
            },
            "edges": [{
                "source": "a",
                "target": "b",
                "relation": "related_to",
                "weight": 0.5,
            }],
        }

        self.snapshots = [{
            "timestamp": "2026-12-01T00:00:00Z",
            "nodes": {"a": 1, "b": 2},
            "edges": [],
        }]

    def test_deterministic_reconstruction(self):
        first = reconstruct(
            self.graph,
            self.snapshots,
        )

        second = reconstruct(
            copy.deepcopy(self.graph),
            copy.deepcopy(self.snapshots),
        )

        self.assertEqual(first, second)

    def test_gate_binding(self):
        result = reconstruct(
            self.graph,
            self.snapshots,
        )

        gate = {
            "metadata_hash": result["index_hash"],
        }

        self.assertTrue(
            verify_gate_binding(
                self.graph,
                self.snapshots,
                gate,
            )
        )

    def test_tampered_gate_rejected(self):
        result = reconstruct(
            self.graph,
            self.snapshots,
        )

        gate = {
            "metadata_hash": "f" * 64,
        }

        self.assertNotEqual(
            result["index_hash"],
            gate["metadata_hash"],
        )

        with self.assertRaises(ValueError):
            verify_gate_binding(
                self.graph,
                self.snapshots,
                gate,
            )


if __name__ == "__main__":
    unittest.main()
