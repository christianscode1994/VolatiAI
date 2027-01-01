import copy
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import g08_evidence_v114 as g08

DEPLOYMENT = "497f6eca-6276-4993-bfeb-53cbbbba6f08"
VERSION = "023e105f-2a42-4f8b-a1c1-73f6a2a30c0f"

def response():
    return {
        "success": True,
        "result": {
            "deployments": [
                {
                    "id": DEPLOYMENT,
                    "versions": [
                        {
                            "version_id": VERSION,
                            "percentage": 100,
                        }
                    ],
                }
            ]
        },
    }

class G08Tests(unittest.TestCase):

    def test_valid_metadata(self):
        result = g08.verify_deployments(
            response(),
            DEPLOYMENT,
            VERSION,
        )
        self.assertEqual(result["status"], "PASS")

    def test_missing_expectation_blocks(self):
        result = g08.verify_deployments(
            response(),
            "",
            "",
        )
        self.assertEqual(result["status"], "BLOCKED")

    def test_wrong_deployment_fails(self):
        result = g08.verify_deployments(
            response(),
            VERSION,
            VERSION,
        )
        self.assertEqual(result["status"], "FAIL")

    def test_wrong_version_fails(self):
        result = g08.verify_deployments(
            response(),
            DEPLOYMENT,
            DEPLOYMENT,
        )
        self.assertEqual(result["status"], "FAIL")

    def test_invalid_traffic_fails(self):
        data = response()
        data["result"]["deployments"][0]["versions"][0][
            "percentage"
        ] = 150

        result = g08.verify_deployments(
            data,
            DEPLOYMENT,
            VERSION,
        )
        self.assertEqual(result["status"], "FAIL")

    def test_boolean_traffic_fails(self):
        data = response()
        data["result"]["deployments"][0]["versions"][0][
            "percentage"
        ] = True

        result = g08.verify_deployments(
            data,
            DEPLOYMENT,
            VERSION,
        )
        self.assertEqual(result["status"], "FAIL")

    def test_malformed_response_blocks(self):
        result = g08.verify_deployments(
            None,
            DEPLOYMENT,
            VERSION,
        )
        self.assertEqual(result["status"], "BLOCKED")

    def test_runtime_source_mismatch(self):
        runtime = {
            "httpStatus": 200,
            "response": {
                "workerName": "sector-slow",
                "sourceDigest": "a" * 64,
                "buildTime": "2026-12-31T22:51:25Z",
            },
        }

        result = g08.verify_runtime(
            runtime,
            "sector-slow",
            "b" * 64,
        )

        self.assertEqual(result["status"], "BLOCKED")

    def test_invalid_build_timestamp(self):
        runtime = {
            "httpStatus": 200,
            "response": {
                "workerName": "sector-slow",
                "sourceDigest": "a" * 64,
                "buildTime": "invalid",
            },
        }

        result = g08.verify_runtime(
            runtime,
            "sector-slow",
            "a" * 64,
        )

        self.assertEqual(result["status"], "FAIL")

if __name__ == "__main__":
    unittest.main()
