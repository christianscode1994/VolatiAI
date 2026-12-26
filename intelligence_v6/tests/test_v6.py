import unittest

from intelligence_v6.temporal import (
    lagged_relationship,
    regime_diagnostics,
)

from intelligence_v6.graph import (
    detect_contradictions,
    infer_indirect_relationships,
)

from intelligence_v6.forecast import (
    walk_forward,
)

from intelligence_v6.epistemic import (
    evidence_level,
)


class TestV6(unittest.TestCase):

    def setUp(self):
        self.x = list(range(1, 41))
        self.y = [
            2 * x + (x % 3)
            for x in self.x
        ]

    def test_lagged_relationship(self):
        result = lagged_relationship(
            self.x,
            self.y,
        )

        self.assertTrue(result)
        self.assertFalse(result[0]["causal"])

    def test_regime_diagnostics(self):
        result = regime_diagnostics(
            self.x,
            self.y,
        )

        self.assertEqual(
            result["status"],
            "diagnostic",
        )

    def test_contradictions(self):
        edges = [
            {
                "source": "a",
                "target": "b",
                "method": "pearson",
                "correlation": 0.5,
            },
            {
                "source": "a",
                "target": "b",
                "method": "pearson",
                "correlation": -0.4,
            },
        ]

        result = detect_contradictions(edges)

        self.assertEqual(len(result), 1)

    def test_indirect_not_verified(self):
        edges = [
            {"source": "a", "target": "b"},
            {"source": "b", "target": "c"},
        ]

        result = infer_indirect_relationships(edges)

        self.assertFalse(result[0]["verified"])

    def test_walk_forward(self):
        result = walk_forward(self.x)

        self.assertGreater(
            len(result["predictions"]),
            0,
        )

    def test_evidence_level(self):
        self.assertEqual(
            evidence_level({}),
            "E0",
        )


if __name__ == "__main__":
    unittest.main()
