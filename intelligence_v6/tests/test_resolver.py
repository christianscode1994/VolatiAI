import json
import tempfile
import unittest
from pathlib import Path

from intelligence_v6.production.resolver import (
    resolve,
)


class TestResolver(unittest.TestCase):

    def write_fixture(self, directory, graph, snapshots):
        graph_path = Path(directory) / "graph.json"
        snapshot_path = Path(directory) / "snapshots.json"

        graph_path.write_text(json.dumps(graph))
        snapshot_path.write_text(json.dumps(snapshots))

        return graph_path, snapshot_path

    def test_missing_reference_veto(self):
        with tempfile.TemporaryDirectory() as tmp:
            graph_path, snapshot_path = self.write_fixture(
                tmp,
                {
                    "edges": [
                        {"source": "a", "target": "b"}
                    ]
                },
                {"snapshots": []},
            )

            result = resolve(
                graph_path=graph_path,
                snapshot_path=snapshot_path,
            )

            self.assertFalse(
                result["publication_allowed"]
            )

            self.assertTrue(
                any(
                    v["reason"] == "missing_evidence_reference"
                    for v in result["vetoes"]
                )
            )

    def test_missing_snapshot_veto(self):
        with tempfile.TemporaryDirectory() as tmp:
            graph_path, snapshot_path = self.write_fixture(
                tmp,
                {
                    "edges": [{
                        "source": "a",
                        "target": "b",
                        "evidence_hash": "abc",
                    }]
                },
                {"snapshots": []},
            )

            result = resolve(
                graph_path=graph_path,
                snapshot_path=snapshot_path,
            )

            self.assertFalse(
                result["publication_allowed"]
            )

            self.assertTrue(
                any(
                    v["reason"] == "missing_snapshot"
                    for v in result["vetoes"]
                )
            )

    def test_deterministic_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            graph_path, snapshot_path = self.write_fixture(
                tmp,
                {"edges": []},
                {"snapshots": []},
            )

            first = resolve(
                graph_path=graph_path,
                snapshot_path=snapshot_path,
            )

            second = resolve(
                graph_path=graph_path,
                snapshot_path=snapshot_path,
            )

            self.assertEqual(
                first["report_hash"],
                second["report_hash"],
            )


if __name__ == "__main__":
    unittest.main()
