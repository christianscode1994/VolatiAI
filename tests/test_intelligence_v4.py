import math
import unittest

from intelligence_v4.core import (
    bh_adjust,
    canonical,
    compare_graphs,
    contradictions,
    correlation,
    digest,
    discover,
    empirical_forecast,
    investigate,
    lagged
)


class IntelligenceTests(unittest.TestCase):

    def setUp(self):
        self.series = {
            "alpha": [float(i) for i in range(1, 61)],
            "beta": [float(i * 2) for i in range(1, 61)],
            "gamma": [
                float((i * 17) % 29)
                for i in range(1, 61)
            ]
        }

    def test_correlation(self):
        self.assertAlmostEqual(
            correlation([1, 2, 3, 4], [2, 4, 6, 8]),
            1.0
        )

    def test_lag(self):
        x, y = lagged([1, 2, 3], [4, 5, 6], 1)
        self.assertEqual(x, [1, 2])
        self.assertEqual(y, [5, 6])

    def test_fdr(self):
        q = bh_adjust([0.01, 0.02, 0.9])
        self.assertAlmostEqual(q[0], 0.03)
        self.assertAlmostEqual(q[1], 0.03)

    def test_deterministic(self):
        a = discover(self.series)
        b = discover(self.series)
        self.assertEqual(canonical(a), canonical(b))
        self.assertEqual(digest(a), digest(b))

    def test_invalid_data(self):
        bad = {"a": [1, math.nan]}
        with self.assertRaises(ValueError):
            discover(bad)

    def test_investigation(self):
        graph = discover(self.series)
        result = investigate(graph, "alpha")
        self.assertGreater(result["total_edges"], 0)

    def test_comparison(self):
        graph = discover(self.series)
        result = compare_graphs(graph, graph)
        self.assertEqual(result["added"], [])
        self.assertEqual(result["removed"], [])

    def test_contradictions(self):
        graph = discover(self.series)
        result = contradictions(graph)
        self.assertIsInstance(result, list)

    def test_forecast(self):
        result = empirical_forecast(self.series["alpha"])
        self.assertTrue(0 <= result["probability_up"] <= 1)
        self.assertTrue(0 <= result["brier"] <= 1)


if __name__ == "__main__":
    unittest.main()
