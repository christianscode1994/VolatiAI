"""Properly-signed parent verification tests.

Reuses tests.test_stateless_trust.fixture() so the registry and signing flow
match what verify_attestation actually expects. The fixture returns
(artifact, attestation, registry, private), so we can:

  1. take the fixture's valid attestation
  2. copy its payload, add 'parents'
  3. re-sign with the fixture's private key
  4. verify — signature is valid, only the parent set varies

This isolates parent-checking behavior from signature/registry validation.
"""
import base64
import unittest

from intelligence_core.trust.attestation import canonical_bytes
from intelligence_core.trust.verify import verify_attestation

try:
    from tests.test_stateless_trust import fixture as _orig_fixture
except Exception as e:
    raise unittest.SkipTest(f"cannot import fixture: {e}")


def _fixture_with_parents(parents):
    """Return (artifact, attestation, registry) with validly-signed parents."""
    artifact, attestation, registry, private = _orig_fixture()
    if parents is not None:
        payload = dict(attestation["payload"])
        payload["parents"] = list(parents)
        sig = private.sign(canonical_bytes(payload))
        attestation = {
            "payload": payload,
            "signature": base64.b64encode(sig).decode(),
        }
    return artifact, attestation, registry


class ParentGuardTests(unittest.TestCase):
    def test_declared_parents_with_known_parents_none_rejected(self):
        """New guard fires: attestation declares parents, known_parents=None."""
        a, att, reg = _fixture_with_parents(["parent-hash-1"])
        with self.assertRaises(ValueError) as ctx:
            verify_attestation(a, att, reg, known_parents=None)
        self.assertIn("known_parents", str(ctx.exception))

    def test_declared_parent_not_in_known_set_rejected(self):
        """Valid signature, declared parent absent from known set -> rejected."""
        a, att, reg = _fixture_with_parents(["parent-hash-1"])
        with self.assertRaises(ValueError):
            verify_attestation(a, att, reg, known_parents={"other-hash"})

    def test_declared_parent_present_accepted(self):
        """Valid signature, declared parent IS in known set -> accepted."""
        a, att, reg = _fixture_with_parents(["parent-hash-1"])
        result = verify_attestation(a, att, reg, known_parents={"parent-hash-1"})
        self.assertTrue(result["verified"])

    def test_no_parents_accepted_with_none(self):
        """No parents declared + known_parents=None -> guard must not fire."""
        a, att, reg = _fixture_with_parents(None)
        result = verify_attestation(a, att, reg, known_parents=None)
        self.assertTrue(result["verified"])

    def test_no_parents_accepted_with_nonempty_set(self):
        """No parents declared + non-empty known set -> accepted."""
        a, att, reg = _fixture_with_parents(None)
        result = verify_attestation(a, att, reg, known_parents={"any-hash"})
        self.assertTrue(result["verified"])


if __name__ == "__main__":
    unittest.main()
