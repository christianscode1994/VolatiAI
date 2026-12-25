import unittest

from intelligence_v4.integration import (
    ARTIFACTS,
    artifact_hash,
    artifact_summary,
    investigate_sector,
    load_artifact,
)


class IntegrationTests(unittest.TestCase):

    def test_artifacts_load(self):
        for name in ARTIFACTS:
            with self.subTest(name=name):
                obj = load_artifact(name)
                self.assertIsInstance(obj, dict)

    def test_hash_determinism(self):
        for name in ARTIFACTS:
            with self.subTest(name=name):
                self.assertEqual(
                    artifact_hash(name),
                    artifact_hash(name)
                )

    def test_summary(self):
        result = artifact_summary("enriched")
        self.assertIn("sha256", result)
        self.assertIn("edges_count", result)

    def test_investigation(self):
        result = investigate_sector(
            "kraken-btc-usd"
        )
        self.assertIn("edges", result)
        self.assertIn("graph_sha256", result)


if __name__ == "__main__":
    unittest.main()
