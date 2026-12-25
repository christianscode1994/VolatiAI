import copy
import unittest

from intelligence_v4.advanced import (
    coverage,
    evidence_bundle,
    investigate,
    lifecycle,
    load_graph,
    sha256,
    validate_graph,
    verify_bundle
)


class AdvancedTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.graph = load_graph()

    def test_graph_valid(self):
        result = validate_graph(self.graph)
        self.assertTrue(result["valid"])

    def test_hash_determinism(self):
        self.assertEqual(
            sha256(self.graph),
            sha256(self.graph)
        )

    def test_coverage(self):
        result = coverage(self.graph)
        self.assertEqual(
            result["connected_nodes"]
            + result["isolated_nodes"],
            result["nodes"]
        )

    def test_evidence(self):
        edge = self.graph["edges"][0]
        bundle = evidence_bundle(edge, self.graph)

        result = verify_bundle(bundle, self.graph)
        self.assertTrue(result["valid"])

    def test_tampering(self):
        edge = self.graph["edges"][0]
        bundle = evidence_bundle(edge, self.graph)
        bundle["claim"]["correlation"] = 0

        result = verify_bundle(bundle, self.graph)
        self.assertFalse(result["valid"])

    def test_investigation(self):
        result = investigate(
            self.graph,
            "kraken-btc-usd"
        )

        self.assertTrue(result["node_exists"])
        self.assertGreater(
            result["total_relationships"], 0
        )

    def test_lifecycle_identity(self):
        result = lifecycle(
            self.graph,
            copy.deepcopy(self.graph)
        )

        self.assertTrue(all(
            c["status"] == "stable"
            for c in result["changes"]
        ))

    def test_invalid_endpoint(self):
        graph = copy.deepcopy(self.graph)
        graph["edges"][0]["a"] = "nonexistent-sector"

        with self.assertRaises(ValueError):
            validate_graph(graph)


if __name__ == "__main__":
    unittest.main()
