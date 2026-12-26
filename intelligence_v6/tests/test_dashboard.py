import unittest

from intelligence_v6.source_health.report import render_dashboard_summary


def _mk_report(sources=None, summary=None, trend=None):
    return {
        "schema": "volatiai-source-health-v1",
        "generated_at": "2026-12-26T00:00:00Z",
        "report_hash": "abc123",
        "source_count": len(sources or []),
        "snapshot_count": 1,
        "sources": sources or [],
        "operational_summary": summary or {
            "currently_failed": [], "repeated_failures": [],
            "recently_recovered": [], "mixed_observations": [],
            "with_missing_intervals": [],
        },
        "snapshot_trend": trend or [],
        "limitations": [],
    }


class TestDashboard(unittest.TestCase):
    def test_duration_section_present_when_failing(self):
        report = _mk_report(sources=[
            {"source_id": "s1", "current_state": "failed",
             "current_failure_duration_seconds": 3600,
             "longest_failure_duration_seconds": 3600,
             "mean_failure_duration_seconds": 3600},
        ], summary={
            "currently_failed": ["s1"], "repeated_failures": [],
            "recently_recovered": [], "mixed_observations": [],
            "with_missing_intervals": [],
        })
        out = render_dashboard_summary(report)
        self.assertIn("Longest current failures", out)
        self.assertIn("s1", out)

    def test_duration_section_absent_when_none_failing(self):
        report = _mk_report()
        out = render_dashboard_summary(report)
        self.assertNotIn("Longest current failures", out)

    def test_duration_formatting(self):
        def _one(seconds):
            return _mk_report(sources=[
                {"source_id": "s1", "current_state": "failed",
                 "current_failure_duration_seconds": seconds,
                 "longest_failure_duration_seconds": seconds,
                 "mean_failure_duration_seconds": seconds},
            ], summary={
                "currently_failed": ["s1"], "repeated_failures": [],
                "recently_recovered": [], "mixed_observations": [],
                "with_missing_intervals": [],
            })

        # 45 seconds -> "45s"  (below minute threshold)
        self.assertIn("45s", render_dashboard_summary(_one(45)))

        # 90 seconds -> "1.5m"  (minute threshold; 90s >= 60s)
        self.assertIn("1.5m", render_dashboard_summary(_one(90)))

        # 2 hours -> "2.0h"
        self.assertIn("2.0h", render_dashboard_summary(_one(7200)))

        # 3 days -> "3.00d"
        self.assertIn("3.00d", render_dashboard_summary(_one(3 * 86400)))

    def test_trend_section_present(self):
        report = _mk_report(trend=[
            {"timestamp": "2026-12-25T00:00:00Z", "healthy": 10, "failed": 2, "total": 12},
            {"timestamp": "2026-12-26T00:00:00Z", "healthy": 11, "failed": 1, "total": 12},
        ])
        out = render_dashboard_summary(report)
        self.assertIn("Snapshot trend", out)
        self.assertIn("2026-12-26", out)

    def test_empty_report_does_not_crash(self):
        report = _mk_report()
        out = render_dashboard_summary(report)
        self.assertIn("VOLATIAI SOURCE-HEALTH DASHBOARD", out)

    def test_fleet_health_line_present(self):
        report = _mk_report(sources=[
            {"source_id": "s1", "current_state": "healthy",
             "current_failure_duration_seconds": None,
             "longest_failure_duration_seconds": 0,
             "mean_failure_duration_seconds": None},
            {"source_id": "s2", "current_state": "failed",
             "current_failure_duration_seconds": 3600,
             "longest_failure_duration_seconds": 3600,
             "mean_failure_duration_seconds": 3600},
        ], summary={
            "currently_failed": ["s2"], "repeated_failures": [],
            "recently_recovered": [], "mixed_observations": ["s2"],
            "with_missing_intervals": [],
        })
        out = render_dashboard_summary(report)
        self.assertIn("Fleet", out)


if __name__ == "__main__":
    unittest.main()
