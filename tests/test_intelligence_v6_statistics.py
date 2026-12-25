import copy
import unittest

from intelligence_v4.statistics_v6 import (
    align,
    create_bundle,
    pearson,
    verify_bundle
)


def observations(multiplier=1):
    return [
        {
            "timestamp": f"2026-01-{i:02d}T00:00:00Z",
            "value": float(i*multiplier)
        }
        for i in range(1, 29)
    ]


class StatisticsTests(unittest.TestCase):

    def test_alignment(self):
        rows = align(
            observations(),
            observations(2)
        )
        self.assertEqual(len(rows), 28)

    def test_pearson(self):
        self.assertAlmostEqual(
            pearson([1,2,3,4], [2,4,6,8]),
            1.0
        )

    def test_bundle(self):
        bundle = create_bundle(
            "a", "b",
            observations(),
            observations(2)
        )
        self.assertEqual(
            bundle["schema"],
            "volatiai.statistics.v6"
        )

    def test_verification(self):
        bundle = create_bundle(
            "a", "b",
            observations(),
            observations(2)
        )
        self.assertTrue(
            verify_bundle(bundle)["valid"]
        )

    def test_tampering(self):
        bundle = create_bundle(
            "a", "b",
            observations(),
            observations(2)
        )
        modified = copy.deepcopy(bundle)
        modified["observations"][0]["x"] = 999

        self.assertFalse(
            verify_bundle(modified)["valid"]
        )

    def test_duplicate_timestamp(self):
        rows = observations()
        rows.append(rows[0])

        with self.assertRaises(ValueError):
            align(rows, observations(2))


if __name__ == "__main__":
    unittest.main()
