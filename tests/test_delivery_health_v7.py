import unittest
from datetime import datetime, timezone

from scripts.delivery_health_v7 import assess


class DeliveryHealthTests(unittest.TestCase):

    def test_missing_state(self):
        result = assess(None)
        self.assertEqual(result["status"], "unknown")

    def test_fresh_receipt(self):
        now = datetime(
            2026, 12, 25, 12,
            tzinfo=timezone.utc
        )

        state = {
            "delivered": {
                "telegram": {
                    "event1": {
                        "acknowledged_at":
                            "2026-12-25T11:00:00Z",
                        "receipt": {
                            "ok": True,
                            "message_id": 123
                        }
                    }
                }
            }
        }

        result = assess(state, now=now)

        self.assertEqual(result["status"], "healthy")
        self.assertEqual(result["last_message_id"], 123)

    def test_stale_receipt(self):
        now = datetime(
            2026, 12, 25, 12,
            tzinfo=timezone.utc
        )

        state = {
            "delivered": {
                "telegram": {
                    "event1": {
                        "acknowledged_at":
                            "2026-12-20T11:00:00Z",
                        "receipt": {
                            "ok": True,
                            "message_id": 123
                        }
                    }
                }
            }
        }

        result = assess(state, now=now)

        self.assertEqual(result["status"], "stale")


if __name__ == "__main__":
    unittest.main()
