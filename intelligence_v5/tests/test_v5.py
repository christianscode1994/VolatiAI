import unittest

from intelligence_v5.verify import (
    content_hash,
    verify_evidence
)

from intelligence_v5.uncertainty import (
    graph_path_report
)

from intelligence_v5.read_only import (
    ReadOnlyIntelligence
)


class TestIntelligenceV5(unittest.TestCase):

    def test_deterministic_hash(self):
        a = {"x": 1, "y": 2}
        b = {"y": 2, "x": 1}

        self.assertEqual(
            content_hash(a),
            content_hash(b)
        )

    def test_evidence_integrity(self):
        evidence = {
            "source": "fixture",
            "observations": [1, 2, 3],
            "method": "fixture",
            "result": 2
        }

        evidence["hash"] = content_hash(evidence)

        report = verify_evidence(evidence)

        self.assertTrue(report["integrity_valid"])

    def test_tampering_detected(self):
        evidence = {
            "source": "fixture",
            "observations": [1, 2, 3],
            "method": "fixture",
            "result": 2
        }

        evidence["hash"] = content_hash(evidence)
        evidence["result"] = 999

        report = verify_evidence(evidence)

        self.assertFalse(report["integrity_valid"])

    def test_uncertainty(self):
        report = graph_path_report(
            [0.9, 0.8, 0.7]
        )

        self.assertAlmostEqual(
            report["conservative_joint_upper_bound"],
            0.7
        )

        self.assertFalse(
            report["causality_established"]
        )

    def test_read_only(self):
        snapshot = {
            "nodes": [{"id": "btc", "value": 1}],
            "edges": []
        }

        adapter = ReadOnlyIntelligence(snapshot)

        node = adapter.query_node("btc")
        node["value"] = 999

        self.assertEqual(
            adapter.query_node("btc")["value"],
            1
        )


if __name__ == "__main__":
    unittest.main()
