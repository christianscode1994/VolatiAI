import json, pathlib, tempfile, unittest
from intelligence_core.trust_checkpoint import Checkpoint, load_checkpoint, verify_no_rollback

class CheckpointTests(unittest.TestCase):
    def test_older_registry_rejected(self):
        with self.assertRaises(ValueError):
            verify_no_rollback({"version": 1}, Checkpoint(version=2, registry_hash="x"))

    def test_equal_registry_accepted(self):
        verify_no_rollback({"version": 2}, Checkpoint(version=2, registry_hash="x"))

    def test_newer_registry_accepted(self):
        verify_no_rollback({"version": 3}, Checkpoint(version=2, registry_hash="x"))

    def test_no_checkpoint_passes(self):
        verify_no_rollback({"version": 0}, None)

    def test_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "cp.json"
            p.write_text(json.dumps({"version": 7, "registry_hash": "abc"}))
            cp = load_checkpoint(p)
            self.assertEqual(cp.version, 7)
            self.assertEqual(cp.registry_hash, "abc")
