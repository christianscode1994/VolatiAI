import unittest
from datetime import datetime, timedelta, timezone
from intelligence_v6.signals.severity import classify


class SeverityTests(unittest.TestCase):
    def test_failed_is_error(self):
        self.assertEqual(classify({"state": "failed"}), "error")

    def test_unknown_is_error(self):
        self.assertEqual(classify({"state": "pending"}), "error")

    def test_recent_transition_is_warn(self):
        recent = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        self.assertEqual(classify({"state": "healthy", "last_transition_at": recent}), "warn")

    def test_old_transition_is_info(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat().replace("+00:00", "Z")
        self.assertEqual(classify({"state": "healthy", "last_transition_at": old}), "info")

    def test_steady_state_is_info(self):
        self.assertEqual(classify({"state": "healthy"}), "info")
