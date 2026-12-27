import unittest

from intelligence_v6.source_health.historical import (
    analyze,
    verify,
)


class HistoricalHealthTests(unittest.TestCase):

    def setUp(self):
        self.sources = [
            f"source-{i:03d}"
            for i in range(211)
        ]

    def test_determinism_and_recovery(self):
        records = [
            {
                "source": "source-000",
                "observed_at": f"2026-12-0{i}T00:00:00Z",
                "state": state,
                "snapshot_hash": f"{i:064x}",
            }
            for i, state in enumerate(
                ["healthy", "failed", "failed", "healthy"],
                start=1,
            )
        ]

        first = analyze(records, self.sources)
        second = analyze(
            list(reversed(records)),
            list(reversed(self.sources)),
        )

        self.assertEqual(first, second)
        self.assertTrue(verify(first))

        summary = first["sources"][0]

        self.assertTrue(summary["repeated_failures"])
        self.assertEqual(summary["recovery_count"], 1)

    def test_integrity_tampering(self):
        report = analyze([], self.sources)

        report["source_count"] = 210

        with self.assertRaises(ValueError):
            verify(report)

    def test_reject_unknown_source(self):
        record = {
            "source": "unknown",
            "observed_at": "2026-12-01T00:00:00Z",
            "state": "healthy",
            "snapshot_hash": "a" * 64,
        }

        with self.assertRaises(ValueError):
            analyze([record], self.sources)


if __name__ == "__main__":
    unittest.main()
