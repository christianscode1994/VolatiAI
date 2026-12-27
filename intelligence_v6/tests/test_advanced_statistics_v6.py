import unittest

from intelligence_v6.verification.advanced_statistics import (
    chronological_holdout,
    effective_sample_size,
    independent_crosscheck,
)


class AdvancedStatisticsTests(unittest.TestCase):

    def setUp(self):
        self.x = list(range(1, 61))
        self.y = [
            2 * value + value % 7
            for value in self.x
        ]

    def test_chronological_holdout(self):
        result = chronological_holdout(
            self.x,
            self.y,
        )

        self.assertEqual(
            result["status"],
            "diagnostic_only",
        )

        self.assertGreater(
            result["holdout_size"],
            0,
        )

    def test_effective_sample_size(self):
        result = effective_sample_size(
            self.x,
            self.y,
        )

        self.assertGreaterEqual(
            result["estimate"],
            1,
        )

        self.assertLessEqual(
            result["estimate"],
            len(self.x),
        )

    def test_independent_crosscheck(self):
        result = independent_crosscheck(
            self.x,
            self.y,
        )

        self.assertTrue(
            result["agreement"]
        )


if __name__ == "__main__":
    unittest.main()
