import unittest

from intelligence_core.conformance.validate import (
    validate_inventory,
    compare_inventories,
)


class ConformanceTests(unittest.TestCase):

    def test_duplicate_paths_rejected(self):
        records = [
            {
                "path": "a.json",
                "sha256": "a" * 64,
            },
            {
                "path": "a.json",
                "sha256": "b" * 64,
            },
        ]

        failures = validate_inventory(records)

        self.assertTrue(failures)

    def test_schema_changes_detected(self):
        reference = [{
            "path": "a.json",
            "sha256": "a" * 64,
        }]

        candidate = [{
            "path": "a.json",
            "sha256": "b" * 64,
        }]

        result = compare_inventories(
            reference,
            candidate,
        )

        self.assertEqual(
            result["changed"],
            ["a.json"],
        )


if __name__ == "__main__":
    unittest.main()
