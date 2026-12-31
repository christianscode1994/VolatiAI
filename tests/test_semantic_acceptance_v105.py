import unittest
import sys
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "scripts"),
)

from semantic_acceptance_v105 import evaluate

class SemanticAcceptanceTests(unittest.TestCase):

    def fixture(self):
        return {
            "active": ["collector-a", "books"],
            "categories": {"books": {}},
            "licenses": {
                "collector-a": {
                    "license": "CC0"
                }
            },
            "units": {
                "_meta": {
                    "policy": "Partial coverage"
                },
                "sectors": {}
            },
            "coverage": {
                "active_sector_count": 2
            },
            "resources": {
                "failures": [],
                "measurements": None
            },
            "baseline": {
                "measurements": {}
            },
            "conformance": {
                "approved": True,
                "failures": [],
                "unresolved": []
            },
        }

    def test_category_does_not_bypass_license(self):
        report = evaluate(**self.fixture())

        self.assertFalse(report["approved"])

        names = {
            x["name"]: x
            for x in report["checks"]
        }

        self.assertEqual(
            names[
                "category_producer_classification"
            ]["status"],
            "BLOCKED",
        )

    def test_missing_collector_license_fails(self):
        data = self.fixture()
        data["active"].append("collector-b")

        report = evaluate(**data)

        names = {
            x["name"]: x
            for x in report["checks"]
        }

        self.assertEqual(
            names[
                "collector_license_coverage"
            ]["status"],
            "FAIL",
        )

    def test_missing_units_not_false_failure(self):
        report = evaluate(**self.fixture())

        names = {
            x["name"]: x
            for x in report["checks"]
        }

        self.assertEqual(
            names["unit_declarations"]["status"],
            "PASS",
        )

    def test_missing_measurements_block(self):
        report = evaluate(**self.fixture())

        names = {
            x["name"]: x
            for x in report["checks"]
        }

        self.assertEqual(
            names["resource_measurements"]["status"],
            "BLOCKED",
        )

    def test_deterministic_digest(self):
        data = self.fixture()

        a = evaluate(**data)
        b = evaluate(**data)

        self.assertEqual(
            a["evidenceDigest"],
            b["evidenceDigest"],
        )

if __name__ == "__main__":
    unittest.main()
