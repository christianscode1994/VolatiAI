import json
import tempfile
import unittest
from pathlib import Path

from intelligence_v6.source_state.loader import observations_from_graph_snapshot


class TestGraphSnapshotLoader(unittest.TestCase):
    def test_missing_file_returns_empty(self):
        obs, hashes = observations_from_graph_snapshot(Path("/nonexistent/snap.json"))
        self.assertEqual(obs, {})
        self.assertEqual(hashes, [])

    def test_empty_snapshots_returns_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "graph_snapshot.json"
            p.write_text(json.dumps({"snapshots": []}), encoding="utf-8")
            obs, hashes = observations_from_graph_snapshot(p)
        self.assertEqual(obs, {})
        self.assertEqual(hashes, [])

    def test_real_graph_snapshot_if_present(self):
        path = Path("data/graph_snapshot.json")
        if not path.exists():
            self.skipTest("data/graph_snapshot.json not present")
        obs, hashes = observations_from_graph_snapshot(path)
        self.assertGreater(len(hashes), 0, "expected at least one snapshot hash")
        self.assertGreater(len(obs), 0, "expected at least one source with observations")

    def test_hashes_are_deterministic(self):
        path = Path("data/graph_snapshot.json")
        if not path.exists():
            self.skipTest("data/graph_snapshot.json not present")
        _, h1 = observations_from_graph_snapshot(path)
        _, h2 = observations_from_graph_snapshot(path)
        self.assertEqual(h1, h2)

    def test_observation_states_are_valid(self):
        path = Path("data/graph_snapshot.json")
        if not path.exists():
            self.skipTest("data/graph_snapshot.json not present")
        obs, _ = observations_from_graph_snapshot(path)
        for source_obs in obs.values():
            for o in source_obs:
                self.assertIn(o.state, ("healthy", "failed", "unknown"))


if __name__ == "__main__":
    unittest.main()
