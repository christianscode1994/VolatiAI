import unittest
from datetime import datetime, timezone

from scripts.delivery_observability_v8 import (
    analyze_runs,
    classify,
    delivery_status
)


NOW = datetime(
    2026, 12, 25, 12,
    tzinfo=timezone.utc
)


class ObservabilityTests(unittest.TestCase):

    def test_no_runs(self):
        result = analyze_runs([], NOW)
        self.assertEqual(
            result["status"], "unknown"
        )

    def test_recent_success(self):
        runs = [{
            "createdAt": "2026-12-25T11:00:00Z",
            "startedAt": "2026-12-25T11:00:00Z",
            "conclusion": "success",
            "status": "completed"
        }]

        result = analyze_runs(runs, NOW)

        self.assertEqual(
            result["status"], "healthy"
        )

    def test_recent_failure(self):
        runs = [{
            "createdAt": "2026-12-25T11:00:00Z",
            "startedAt": "2026-12-25T11:00:00Z",
            "conclusion": "failure",
            "status": "completed"
        }]

        result = analyze_runs(runs, NOW)

        self.assertEqual(
            result["consecutive_failures"], 1
        )

    def test_quiet(self):
        result = classify(
            {"status": "healthy"},
            {"status": "unknown"},
            pending_count=0
        )

        self.assertEqual(result, "quiet")

    def test_unknown_without_pending(self):
        result = classify(
            {"status": "healthy"},
            {"status": "healthy"},
            pending_count=None
        )

        self.assertEqual(result, "unknown")

    def test_missing_receipts(self):
        result = delivery_status(None, NOW)

        self.assertEqual(
            result["status"], "unknown"
        )


if __name__ == "__main__":
    unittest.main()
