import subprocess
import sys
import tempfile
import unittest


class ConsumerMigrationTests(unittest.TestCase):

    def run_module(self, module, *args):
        return subprocess.run(
            [sys.executable, "-m", module, *args],
            capture_output=True,
            text=True,
        )

    def test_dashboard_verified_default(self):
        result = self.run_module(
            "intelligence_v6.cli.dashboard",
            "--json",
        )

        self.assertEqual(
            result.returncode,
            0,
            result.stderr,
        )

    def test_dashboard_rejects_unverified_report(self):
        result = self.run_module(
            "intelligence_v6.cli.dashboard",
            "--report",
            "data/source_health_report.json",
        )

        self.assertNotEqual(result.returncode, 0)

    def test_source_state_verified_default(self):
        result = self.run_module(
            "intelligence_v6.source_state.cli",
        )

        self.assertEqual(
            result.returncode,
            0,
            result.stderr,
        )

    def test_missing_active_release_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_module(
                "intelligence_v6.source_state.cli",
                "--destination",
                directory,
            )

            self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
