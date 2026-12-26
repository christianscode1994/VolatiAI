import copy
import unittest

from intelligence_v5.fixtures.example import (
    example_snapshot,
)

from intelligence_v5.integration.evidence import (
    verify_claim,
)

from intelligence_v5.integration.graph import (
    build_graph,
)

from intelligence_v5.integration.replay import (
    replay,
    verify_replay,
)

from intelligence_v5.integration.mcp import (
    ReadOnlyMCP,
)


class TestV5Integration(unittest.TestCase):

    def setUp(self):
        self.snapshot = example_snapshot()

    def test_statistical_reproduction(self):
        claim = self.snapshot["claims"][0]

        result = verify_claim(claim)

        self.assertTrue(result["verified"])
        self.assertTrue(
            result["statistical_verification"]["reproduced"]
        )

    def test_tampering_rejected(self):
        claim = copy.deepcopy(
            self.snapshot["claims"][0]
        )

        claim["observations"]["x"][0] = 999

        result = verify_claim(claim)

        self.assertFalse(result["verified"])

    def test_graph_provenance(self):
        graph = build_graph(
            self.snapshot["claims"]
        )

        self.assertEqual(len(graph["edges"]), 1)

        edge = graph["edges"][0]

        self.assertTrue(edge["verified"])
        self.assertFalse(edge["causal"])
        self.assertIn(
            "confidence_interval_95",
            edge,
        )

    def test_replay_determinism(self):
        result = verify_replay(self.snapshot)

        self.assertTrue(result["identical"])

    def test_mcp_read_only(self):
        before = copy.deepcopy(self.snapshot)

        server = ReadOnlyMCP(self.snapshot)

        result = server.handle({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "volatiai_graph",
                "arguments": {},
            },
        })

        self.assertIn("result", result)
        self.assertEqual(
            before,
            self.snapshot,
        )

    def test_mcp_unknown_tool(self):
        server = ReadOnlyMCP(self.snapshot)

        result = server.handle({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "write_kv",
                "arguments": {},
            },
        })

        self.assertIn("error", result)

    def test_identical_graph(self):
        first = replay(self.snapshot)
        second = replay(self.snapshot)

        self.assertEqual(
            first["graph_hash"],
            second["graph_hash"],
        )


if __name__ == "__main__":
    unittest.main()
