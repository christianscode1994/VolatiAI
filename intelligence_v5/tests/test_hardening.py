import unittest

from intelligence_v5.hardening.canonical import (
    compare_with_js,
)

from intelligence_v5.hardening.statistics import (
    verify_v4_method,
)

from intelligence_v5.hardening.graph_audit import (
    audit_graph,
)


class TestHardening(unittest.TestCase):

    def test_js_python_canonical_parity(self):
        value = {
            "b": [1, 2, 3],
            "a": {"x": "hello"},
        }

        result = compare_with_js(value)

        self.assertTrue(result["match"])

    def test_unsupported_method_rejected(self):
        result = verify_v4_method({
            "method": "unknown_method",
        })

        self.assertFalse(result["verified"])

    def test_dangling_edge_detected(self):
        graph = {
            "nodes": [{"id": "a"}],
            "edges": [{
                "source": "a",
                "target": "missing",
                "relationship": "association",
            }],
        }

        result = audit_graph(graph)

        self.assertFalse(result["valid"])

    def test_causal_warning(self):
        graph = {
            "nodes": [
                {"id": "a"},
                {"id": "b"},
            ],
            "edges": [{
                "source": "a",
                "target": "b",
                "causal": True,
            }],
        }

        result = audit_graph(graph)

        self.assertIn(
            "causal_claim_requires_review",
            result["warnings"],
        )


if __name__ == "__main__":
    unittest.main()
