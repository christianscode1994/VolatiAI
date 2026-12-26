import unittest
from datetime import datetime, timezone
from intelligence_v6.source_health.models import Observation
from intelligence_v6.source_health.analyzer import analyze_source
from intelligence_v6.source_health.report import build_report, compute_hash

def ts(day, hour=0): return f"2026-12-{day:02d}T{hour:02d}:00:00Z"

class TestSourceHealth(unittest.TestCase):
    def test_failure_episode_and_recovery(self):
        obs = [Observation(ts(22), "healthy", source_id="s"),
               Observation(ts(23), "failed", source_id="s"),
               Observation(ts(24), "healthy", source_id="s")]
        s = analyze_source("s", obs, now=datetime(2026,12,25,tzinfo=timezone.utc))
        self.assertEqual(s.failure_episodes, 1)
        self.assertEqual(s.recovery_count, 1)
        self.assertAlmostEqual(s.longest_failure_duration_seconds, 86400.0)
        self.assertTrue(s.mixed_observations)

    def test_current_failure_duration(self):
        obs = [Observation(ts(22), "healthy", source_id="s"),
               Observation(ts(24), "failed", source_id="s")]
        s = analyze_source("s", obs, now=datetime(2026,12,25,tzinfo=timezone.utc))
        self.assertEqual(s.current_state, "failed")
        self.assertAlmostEqual(s.current_failure_duration_seconds, 86400.0)

    def test_repeated_failure(self):
        obs = [Observation(ts(20), "healthy", source_id="s"),
               Observation(ts(21), "failed", source_id="s"),
               Observation(ts(22), "healthy", source_id="s"),
               Observation(ts(23), "failed", source_id="s"),
               Observation(ts(24), "healthy", source_id="s")]
        s = analyze_source("s", obs, now=datetime(2026,12,25,tzinfo=timezone.utc))
        self.assertEqual(s.failure_episodes, 2)
        self.assertTrue(s.repeated_failure)

    def test_missing_interval(self):
        obs = [Observation(ts(22), "healthy", source_id="s"),
               Observation("2026-12-24T06:00:00Z", "healthy", source_id="s")]
        s = analyze_source("s", obs, now=datetime(2026,12,25,tzinfo=timezone.utc))
        self.assertEqual(len(s.missing_intervals), 1)

    def test_report_hash_deterministic(self):
        obs = {"s": [Observation(ts(22), "healthy", source_id="s"),
                     Observation(ts(23), "failed", source_id="s")]}
        r1 = build_report(obs, ["h1"], "2026-12-25T00:00:00Z")
        r2 = build_report(obs, ["h1"], "2026-12-25T00:00:00Z")
        self.assertEqual(r1["report_hash"], r2["report_hash"])
        self.assertEqual(r1["report_hash"], compute_hash(r1))

if __name__ == "__main__":
    unittest.main()
