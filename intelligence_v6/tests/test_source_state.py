import unittest

from intelligence_v6.source_state.engine import (
    analyze,
    normalize_edge,
)


def snapshot(timestamp, state):
    return {
        "timestamp": timestamp,
        "edges": [{
            "from": (
                f"source:example:{state}:0"
            ),
            "to": "claim:example",
            "relation": (
                "supports"
                if state == "healthy"
                else "contradicts"
            ),
            "weight": (
                1.0
                if state == "healthy"
                else 0.5
            ),
        }],
    }


class TestSourceState(unittest.TestCase):

    def test_transition_and_recovery(self):
        result = analyze([
            snapshot("2026-01-01T00:00:00Z", "healthy"),
            snapshot("2026-01-02T00:00:00Z", "failed"),
            snapshot("2026-01-03T00:00:00Z", "healthy"),
        ])

        relationship = result["relationships"][0]

        self.assertEqual(
            relationship["failure_episodes"],
            1,
        )

        self.assertEqual(
            relationship["recovery_episodes"],
            1,
        )

    def test_conflicting_source_rejected(self):
        with self.assertRaises(ValueError):
            normalize_edge({
                "source": "source:a:healthy:0",
                "from": "source:b:healthy:0",
                "to": "claim:a",
                "relation": "supports",
            })

    def test_mismatched_claim_rejected(self):
        with self.assertRaises(ValueError):
            normalize_edge({
                "from": "source:a:healthy:0",
                "to": "claim:b",
                "relation": "supports",
            })

    def test_deterministic(self):
        snapshots = [
            snapshot("2026-01-01T00:00:00Z", "healthy"),
            snapshot("2026-01-02T00:00:00Z", "failed"),
        ]

        self.assertEqual(
            analyze(snapshots)["report_hash"],
            analyze(snapshots)["report_hash"],
        )


if __name__ == "__main__":
    unittest.main()
