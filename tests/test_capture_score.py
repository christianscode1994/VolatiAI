import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from intelligence_v7.calibration import score_captured as sc


class TestClassify(unittest.TestCase):
    def test_hit_up(self):
        o, p = sc.classify(100.0, 105.0, "up")
        self.assertEqual(o, "hit"); self.assertAlmostEqual(p, 5.0, places=2)

    def test_miss_up(self):
        o, p = sc.classify(100.0, 96.0, "up")
        self.assertEqual(o, "miss")

    def test_hit_down(self):
        o, p = sc.classify(100.0, 95.0, "down")
        self.assertEqual(o, "hit")

    def test_inconclusive_noise(self):
        o, p = sc.classify(100.0, 100.2, "up")
        self.assertEqual(o, "inconclusive")

    def test_none_values(self):
        o, p = sc.classify(None, 105.0, "up")
        self.assertEqual(o, "inconclusive")

    def test_zero_fired(self):
        o, p = sc.classify(0.0, 105.0, "up")
        self.assertEqual(o, "inconclusive")


class TestEndToEnd(unittest.TestCase):
    def test_score_new_capture(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            captured = td / "captured.jsonl"
            outcomes = td / "outcomes.jsonl"
            now_ms = 1766449200000
            old = now_ms - 8 * 86400 * 1000  # 8 days ago -> past 7d window
            captured.write_text(json.dumps({
                "schema": "volatiai.captured_signal.v1",
                "captured_at": old,
                "sector": "kraken-btc-usd",
                "severity": "alert",
                "confidence": 1,
                "value": 100.0,
                "previous_value": 90.0,
                "pct_change": 11.1,
                "window_days": 30.3,
                "metric": "btc_usd",
                "summary": "test",
            }) + "\n")

            with mock.patch.object(sc, "CAPTURED", captured), \
                 mock.patch.object(sc, "OUTCOMES", outcomes), \
                 mock.patch.object(sc, "fetch_current", return_value=105.0), \
                 mock.patch.object(sc.time, "time", return_value=now_ms/1000):
                sc.main()

            self.assertTrue(outcomes.exists())
            rec = json.loads(outcomes.read_text().splitlines()[0])
            self.assertEqual(rec["outcome"], "hit")
            self.assertEqual(rec["direction"], "up")
            self.assertAlmostEqual(rec["actual_change_pct"], 5.0, places=2)
            self.assertEqual(rec["signal_type"], "alert")


if __name__ == "__main__":
    unittest.main()
