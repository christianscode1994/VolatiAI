import unittest

from intelligence_v4.statistics_v6 import (
    parse_timestamp,
    align
)


class DateTests(unittest.TestCase):

    def test_date_only(self):
        self.assertEqual(
            parse_timestamp("2026-11-24"),
            "2026-11-24"
        )

    def test_invalid_date(self):
        with self.assertRaises(ValueError):
            parse_timestamp("2026-02-30")

    def test_timezone_naive_datetime(self):
        with self.assertRaises(ValueError):
            parse_timestamp("2026-11-24T12:00:00")

    def test_daily_alignment(self):
        a = [
            {"timestamp": "2026-11-24", "value": 1},
            {"timestamp": "2026-11-25", "value": 2}
        ]

        b = [
            {"timestamp": "2026-11-24", "value": 3},
            {"timestamp": "2026-11-25", "value": 4}
        ]

        self.assertEqual(len(align(a, b)), 2)


if __name__ == "__main__":
    unittest.main()
