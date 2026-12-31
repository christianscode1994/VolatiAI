import unittest
from intelligence_core.contradiction.resolution import Resolution
from intelligence_core.graph.resolution_edges import edge_from_resolution

class EdgeTests(unittest.TestCase):
    def test_resolved_emits_edge(self):
        r = Resolution(winner=1, rule="reliability", confidence=0.9)
        e = edge_from_resolution("a", "b", r)
        self.assertIsNotNone(e)
        self.assertEqual(e["rule"], "reliability")
        self.assertEqual(e["confidence"], 0.9)

    def test_unresolved_emits_no_edge(self):
        r = Resolution(winner=None, rule="unresolved", confidence=0.0, unresolved=True)
        self.assertIsNone(edge_from_resolution("a", "b", r))


if __name__ == "__main__":
    unittest.main()
