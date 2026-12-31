import unittest
from intelligence_core.reputation.score import score, update

class ReputationTests(unittest.TestCase):
    def test_prior_half_when_empty(self):
        self.assertEqual(score(0, 0), 0.5)

    def test_wins_raise(self):
        self.assertGreater(score(10, 0), score(0, 0))

    def test_losses_lower(self):
        self.assertLess(score(0, 10), score(0, 0))

    def test_update_records_win(self):
        r = update({}, "src", won=True)
        self.assertEqual(r["src"]["wins"], 1)
        self.assertEqual(r["src"]["losses"], 0)
        self.assertGreater(r["src"]["score"], 0.5)

    def test_update_records_loss(self):
        r = update({}, "src", won=False)
        self.assertLess(r["src"]["score"], 0.5)

    def test_bounds(self):
        for w, l in [(0, 0), (100, 0), (0, 100), (5, 5)]:
            self.assertGreaterEqual(score(w, l), 0.0)
            self.assertLessEqual(score(w, l), 1.0)

    def test_negative_rejected(self):
        with self.assertRaises(ValueError):
            score(-1, 0)


if __name__ == "__main__":
    unittest.main()
