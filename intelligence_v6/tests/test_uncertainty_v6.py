import unittest

from intelligence_v6.verification.uncertainty import (
    fisher_interval,
    bonferroni_alpha,
    temporal_stability,
    leave_one_out_sensitivity,
)


class UncertaintyTests(unittest.TestCase):

    def setUp(self):
        self.x = list(range(1, 41))
        self.y = [
            2 * value + value % 5
            for value in self.x
        ]

    def test_confidence_interval(self):
        result = fisher_interval(
            self.x,
            self.y,
        )

        self.assertLess(
            result["lower"],
            result["estimate"],
        )

        self.assertGreater(
            result["upper"],
            result["estimate"],
        )

    def test_multiple_comparisons(self):
        self.assertAlmostEqual(
            bonferroni_alpha(0.05, 10),
            0.005,
        )

    def test_temporal_stability(self):
        result = temporal_stability(
            self.x,
            self.y,
        )

        self.assertEqual(
            result["status"],
            "diagnostic_only",
        )

    def test_sensitivity(self):
        result = leave_one_out_sensitivity(
            self.x,
            self.y,
        )

        self.assertGreaterEqual(
            result["maximum_r"],
            result["minimum_r"],
        )


if __name__ == "__main__":
    unittest.main()
