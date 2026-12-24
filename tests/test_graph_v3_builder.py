
import sys
import unittest
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1]/"scripts")
)

from graph_v3 import build_graph,validate_graph,compare_graphs


class GraphBuilderTests(unittest.TestCase):

    def test_empty_graph(self):
        graph=build_graph({}, {})
        self.assertEqual(graph["nodes"],[])
        self.assertEqual(graph["edges"],[])

    def test_unknown_excluded(self):
        histories={"unknown":{"2026-01-01":100}}
        graph=build_graph(histories,{})
        self.assertEqual(graph["nodes"],[])

    def test_duplicate_nodes_rejected(self):
        with self.assertRaises(ValueError):
            validate_graph({
                "nodes":["a","a"],
                "edges":[]
            })

    def test_dangling_edge_rejected(self):
        with self.assertRaises(ValueError):
            validate_graph({
                "nodes":["a"],
                "edges":[{
                    "a":"a",
                    "b":"missing"
                }]
            })

    def test_comparison(self):
        old={"nodes":["a","b"],"edges":[]}
        new={"nodes":["a"],"edges":[]}

        result=compare_graphs(new,old)

        self.assertEqual(result["node_delta"],-1)

    def test_valid_empty_graph(self):
        self.assertTrue(validate_graph({
            "nodes":[],
            "edges":[]
        }))
