import unittest

from intelligence_v6.schema import (
    validate_semantic_graph,
)


class TestNodeSchema(unittest.TestCase):

    def test_dictionary_nodes(self):
        graph = {
            "nodes": {
                "copper": 91,
                "shipping": 87,
                "manufacturing": 94,
            },
            "edges": [
                {
                    "source": "copper",
                    "target": "manufacturing",
                    "relation": "supports",
                    "weight": 0.82,
                },
                {
                    "source": "shipping",
                    "target": "manufacturing",
                    "relation": "supports",
                    "weight": 0.77,
                },
            ],
        }

        result = validate_semantic_graph(graph)

        self.assertTrue(result["valid"])
        self.assertEqual(result["node_count"], 3)
        self.assertEqual(result["edge_count"], 2)

    def test_dangling_edge(self):
        graph = {
            "nodes": {"a": 1},
            "edges": [{
                "source": "a",
                "target": "missing",
                "relation": "supports",
            }],
        }

        result = validate_semantic_graph(graph)

        self.assertFalse(result["valid"])

    def test_duplicate_relationship(self):
        edge = {
            "source": "a",
            "target": "b",
            "relation": "supports",
        }

        graph = {
            "nodes": {
                "a": 1,
                "b": 2,
            },
            "edges": [edge, edge.copy()],
        }

        result = validate_semantic_graph(graph)

        self.assertFalse(result["valid"])

    def test_invalid_node_value(self):
        graph = {
            "nodes": {
                "a": float("nan"),
            },
            "edges": [],
        }

        result = validate_semantic_graph(graph)

        self.assertFalse(result["valid"])


if __name__ == "__main__":
    unittest.main()
