import unittest

from intelligence_v6.lifecycle.engine import (
    analyze,
)


def snapshot(timestamp, edges):
    return {
        "timestamp": timestamp,
        "nodes": [],
        "edges": edges,
        "node_count": 0,
        "edge_count": len(edges),
    }


EDGE = {
    "source": "a",
    "target": "b",
    "relation": "supports",
    "weight": 0.5,
}


class TestLifecycle(unittest.TestCase):

    def test_add_remove_reappear(self):
        snapshots = [
            snapshot("2026-01-01T00:00:00Z", [EDGE]),
            snapshot("2026-01-02T00:00:00Z", []),
            snapshot("2026-01-03T00:00:00Z", [EDGE]),
        ]

        report = analyze(snapshots)

        relationship = report["relationships"][0]

        self.assertEqual(
            relationship["reappearance_count"],
            1,
        )

        self.assertTrue(
            relationship["currently_present"]
        )

    def test_change_detection(self):
        changed = dict(EDGE)
        changed["weight"] = 0.8

        report = analyze([
            snapshot("2026-01-01T00:00:00Z", [EDGE]),
            snapshot("2026-01-02T00:00:00Z", [changed]),
        ])

        self.assertEqual(
            report["evolution"][1]["changed"],
            1,
        )

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            analyze([
                snapshot(
                    "2026-01-01T00:00:00Z",
                    [EDGE, EDGE],
                )
            ])

    def test_deterministic(self):
        snapshots = [
            snapshot("2026-01-01T00:00:00Z", [EDGE]),
            snapshot("2026-01-02T00:00:00Z", [EDGE]),
        ]

        self.assertEqual(
            analyze(snapshots)["report_hash"],
            analyze(snapshots)["report_hash"],
        )


if __name__ == "__main__":
    unittest.main()
