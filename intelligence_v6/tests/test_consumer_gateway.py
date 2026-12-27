import tempfile
import unittest

from intelligence_v6.consumers.gateway import load


class ConsumerGatewayTests(unittest.TestCase):

    def test_active_release(self):
        report = load("health")
        self.assertEqual(report["source_count"], 211)

    def test_missing_active_release_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(
                (FileNotFoundError, ValueError)
            ):
                load("health", destination=directory)

    def test_explicit_legacy_mode(self):
        report = load("health", legacy=True)
        self.assertEqual(report["source_count"], 211)


if __name__ == "__main__":
    unittest.main()
