import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from v111_evidence_dag import order_graph


class EvidenceDAGTests(unittest.TestCase):

    def test_valid_order(self):
        graph = {
            "a": {"depends": []},
            "b": {"depends": ["a"]},
        }

        self.assertEqual(
            order_graph(graph),
            ["a", "b"],
        )

    def test_cycle_rejected(self):
        graph = {
            "a": {"depends": ["b"]},
            "b": {"depends": ["a"]},
        }

        with self.assertRaises(ValueError):
            order_graph(graph)

    def test_missing_dependency_rejected(self):
        graph = {
            "a": {"depends": ["missing"]},
        }

        with self.assertRaises(ValueError):
            order_graph(graph)


if __name__ == "__main__":
    unittest.main()
