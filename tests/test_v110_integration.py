import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import v110_integration as integration


class IntegrationTests(unittest.TestCase):

    def test_empty_evidence_blocks(self):
        self.assertEqual(
            integration.evaluate([]),
            "BLOCKED",
        )

    def test_failed_evidence_blocks(self):
        checks = [
            integration.check("a", "PASS"),
            integration.check("b", "FAIL"),
        ]
        self.assertEqual(
            integration.evaluate(checks),
            "FAIL",
        )

    def test_missing_evidence_blocks(self):
        checks = [
            integration.check("a", "PASS"),
            integration.check("b", "BLOCKED"),
        ]
        self.assertEqual(
            integration.evaluate(checks),
            "BLOCKED",
        )

    def test_valid_status_aggregation(self):
        checks = [
            integration.check("a", "PASS"),
            integration.check("b", "PASS"),
        ]
        self.assertEqual(
            integration.evaluate(checks),
            "PASS",
        )

    def test_unverified_performance_blocks(self):
        report = {
            "sourceDigest": "abc",
            "allMeasurementsPassed": True,
            "baselineComparisonVerified": False,
            "independentProvenanceVerified": False,
        }

        result = integration.verify_performance(
            report, "abc"
        )

        self.assertEqual(
            result["status"],
            "BLOCKED",
        )

    def test_source_mismatch_blocks(self):
        report = {
            "sourceDigest": "incorrect",
            "allMeasurementsPassed": True,
        }

        result = integration.verify_performance(
            report, "expected"
        )

        self.assertEqual(
            result["status"],
            "BLOCKED",
        )

    def test_self_reported_trust_is_insufficient(self):
        report = {
            "sourceDigest": "abc",
            "allMeasurementsPassed": True,
            "baselineComparisonVerified": True,
            "independentProvenanceVerified": True,
        }

        result = integration.verify_performance(
            report, "abc"
        )

        self.assertEqual(
            result["status"],
            "BLOCKED",
        )


if __name__ == "__main__":
    unittest.main()
