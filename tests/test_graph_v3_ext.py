import sys, unittest
from datetime import date, timedelta
sys.path.insert(0, "scripts")

from graph_v3_ext import (
    paired_lag, analyze_lagged, partial_correlation, find_confounders,
)


def _series(values, start="2026-01-01"):
    out, d = {}, date.fromisoformat(start)
    for i, v in enumerate(values):
        out[(d + timedelta(days=i)).isoformat()] = v
    return out


class ExtTests(unittest.TestCase):
    def test_paired_lag_zero(self):
        x, y = paired_lag(_series([1,2,3,4]), _series([10,20,30,40]),
                          "temperature", "temperature", 0)
        self.assertEqual((x, y), ([1,1,1], [10,10,10]))

    def test_paired_lag_pos(self):
        x, y = paired_lag(_series([1,2,3,4]), _series([10,20,30,40]),
                          "temperature", "temperature", 1)
        self.assertEqual((x, y), ([1,1], [10,10]))

    def test_paired_lag_neg(self):
        x, y = paired_lag(_series([1,2,3,4]), _series([10,20,30,40]),
                          "temperature", "temperature", -1)
        self.assertEqual((x, y), ([1,1], [10,10]))

    def test_partial_zero(self):
        # r_xy = r_xc * r_yc => partial = 0
        self.assertAlmostEqual(partial_correlation(0.3, 0.5, 0.6), 0.0, places=6)

    def test_partial_negative(self):
        # r_xy=0, r_xc=r_yc=0.5 => partial = -1/3
        self.assertAlmostEqual(partial_correlation(0.0, 0.5, 0.5), -1/3, places=6)

    def test_partial_none(self):
        self.assertIsNone(partial_correlation(None, 0.5, 0.5))
        self.assertIsNone(partial_correlation(0.5, None, 0.5))

    def test_analyze_lagged_insufficient(self):
        self.assertIsNone(analyze_lagged(_series([1,2,3]), _series([1,2,3]),
                                         "temperature", "temperature", min_n=30))

    def test_find_confounders(self):
        m = {("a","c"): 0.9, ("b","c"): 0.8, ("a","d"): 0.1}
        r = find_confounders(m, "a", "b", ["c", "d", "e"])
        self.assertEqual(r[0][0], "c")


if __name__ == "__main__":
    unittest.main()
