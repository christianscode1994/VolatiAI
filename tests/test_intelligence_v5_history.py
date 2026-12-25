import unittest
from datetime import datetime, timezone

from intelligence_v4.history_v5 import (
    analyze,
    edge_identity,
    load_snapshots
)


class HistoryTests(unittest.TestCase):

    def test_edge_identity(self):
        self.assertEqual(
            edge_identity({"a": "btc", "b": "eth"}),
            ("btc", "eth")
        )

    def test_reverse_identity(self):
        self.assertEqual(
            edge_identity({"a": "eth", "b": "btc"}),
            ("btc", "eth")
        )

    def test_real_snapshots(self):
        snapshots = load_snapshots()
        self.assertGreater(len(snapshots), 0)

    def test_analysis(self):
        snapshots = load_snapshots()
        result = analyze(snapshots)

        self.assertEqual(
            result["snapshot_count"],
            len(snapshots)
        )

    def test_add_remove(self):
        t1 = datetime(2026, 1, 1, tzinfo=timezone.utc)
        t2 = datetime(2026, 1, 2, tzinfo=timezone.utc)

        snapshots = [
            {
                "timestamp": t1,
                "edges": {("a", "b"): {"correlation": 0.5}},
                "unsupported_edges": 0
            },
            {
                "timestamp": t2,
                "edges": {("a", "c"): {"correlation": 0.7}},
                "unsupported_edges": 0
            }
        ]

        result = analyze(snapshots)

        self.assertEqual(
            result["transitions"][0]["added"], 1
        )
        self.assertEqual(
            result["transitions"][0]["removed"], 1
        )


if __name__ == "__main__":
    unittest.main()
