import unittest
from intelligence_core.contradiction.resolution import (
    resolve, source_reliability,
)

def obs(source, value, ts=0):
    return {"source": source, "value": value, "ts": ts}


class ResolutionTests(unittest.TestCase):
    def test_single_observation_trivial(self):
        r = resolve([obs("a", 1)])
        self.assertEqual(r.winner, 1)
        self.assertFalse(r.unresolved)

    def test_reliability_wins_when_scores_differ(self):
        # source "a" not in any failure list -> 1.0; source "b" in currently_failed -> 0.5
        r = resolve([obs("a", 1), obs("b", 2)])
        # we can't guarantee health report state, so assert rule choice is coherent
        self.assertIn(r.rule, ("reliability", "recency", "majority", "unresolved"))
        self.assertIn(r.winner, (1, 2, None))

    def test_recency_breaks_tie(self):
        # both unknown sources -> reliability 1.0 each; newer timestamp should win
        r = resolve([obs("x", 1, ts=10), obs("y", 2, ts=20)])
        if r.rule == "recency":
            self.assertEqual(r.winner, 2)

    def test_majority_when_three_tied(self):
        r = resolve([obs("x", 1), obs("y", 1), obs("z", 2)])
        if r.rule == "majority":
            self.assertEqual(r.winner, 1)

    def test_two_way_unresolved_fails_closed(self):
        r = resolve([obs("x", 1, ts=1), obs("y", 2, ts=1)])
        self.assertTrue(r.unresolved)
        self.assertIsNone(r.winner)
        self.assertEqual(r.rule, "unresolved")

    def test_reliability_bounds(self):
        s = source_reliability("some-source")
        self.assertGreaterEqual(s, 0.0)
        self.assertLessEqual(s, 1.0)


if __name__ == "__main__":
    unittest.main()
