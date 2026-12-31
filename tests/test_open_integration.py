import unittest

from intelligence_core.integration.connectors import (
    ConnectorContract,
    normalize_connector_record,
    restore_connector_record,
)

from intelligence_core.integration.hooks import (
    HookPolicy,
    execute_hook,
)

from intelligence_core.integration.forks import (
    verify_fork,
)

from intelligence_core.integration.conformance import (
    verify_roundtrip,
    release_decision,
)


def connector():
    return ConnectorContract(
        identifier="example",
        version="1",
        source="example-source",
        input_schema="json",
        output_schema="evidence_v1",
        allowed_hosts=("example.com",),
        license_reference="license-record",
    )


class OpenIntegrationTests(unittest.TestCase):

    def test_connector_roundtrip(self):
        record = {
            "value": 1,
            "nested": {
                "revision": 2,
            },
        }

        result = verify_roundtrip(
            connector(),
            record,
        )

        self.assertTrue(
            result["passed"]
        )

    def test_tampering_rejected(self):
        envelope = normalize_connector_record(
            connector(),
            {"value": 1},
        )

        envelope["original"]["value"] = 2

        with self.assertRaises(ValueError):
            restore_connector_record(
                envelope
            )

    def test_forbidden_hook_capability(self):
        policy = HookPolicy(
            "unsafe",
            frozenset({
                "read_evidence",
                "write_kv",
            }),
        )

        with self.assertRaises(
            PermissionError
        ):
            execute_hook(
                policy,
                lambda value: value,
                {},
            )

    def test_fork_missing_contracts(self):
        result = verify_fork({
            "contracts": [
                "evidence_v1",
            ],
        })

        self.assertFalse(
            result["compatible"]
        )

    def test_release_fails_closed(self):
        decision = release_decision({
            "security": {
                "passed": True,
            },
            "provenance": {
                "passed": False,
            },
        })

        self.assertFalse(
            decision["approved"]
        )


if __name__ == "__main__":
    unittest.main()
