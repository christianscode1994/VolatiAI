import json, tempfile, unittest
from pathlib import Path
from intelligence_v6.source_metadata.publisher import (METADATA_SCHEMA,
    build_metadata_from_snapshots, compute_metadata_hash, publish, verify_metadata_integrity)

def write_snap(d, name, ts, sources):
    (d/name).write_text(json.dumps({"timestamp": ts, "sources": sources}), encoding="utf-8")

class TestMetadata(unittest.TestCase):
    def _fixture(self):
        d = Path(tempfile.mkdtemp()); sd = d/"snaps"; sd.mkdir()
        write_snap(sd, "s1.json", "2026-12-22T00:00:00Z",
                   [{"source_id":"a","health":"healthy"},{"source_id":"b","health":"healthy"}])
        write_snap(sd, "s2.json", "2026-12-23T00:00:00Z",
                   [{"source_id":"a","health":"failed"},{"source_id":"b","health":"healthy"}])
        write_snap(sd, "s3.json", "2026-12-24T00:00:00Z",
                   [{"source_id":"a","health":"healthy"},{"source_id":"b","health":"failed"}])
        return d, sd

    def test_schema_and_hash(self):
        d, sd = self._fixture()
        m, r = build_metadata_from_snapshots(sd, generated_at="2026-12-25T00:00:00Z")
        self.assertEqual(m["schema"], METADATA_SCHEMA)
        self.assertEqual(m["metadata_hash"], compute_metadata_hash(m))
        self.assertEqual(m["relationship_count"], 2)
        self.assertEqual(r["source_count"], 2)

    def test_integrity_check_passes(self):
        d, sd = self._fixture()
        m, r = build_metadata_from_snapshots(sd, generated_at="2026-12-25T00:00:00Z")
        publish(m, r, d/"out")
        ok, errs = verify_metadata_integrity(d/"out"/"metadata.json", d/"out"/"source_health_report.json")
        self.assertTrue(ok, errs)

    def test_integrity_rejects_tampered(self):
        d, sd = self._fixture()
        m, r = build_metadata_from_snapshots(sd, generated_at="2026-12-25T00:00:00Z")
        m["relationships"][0]["current_state"] = "tampered"
        publish(m, r, d/"out")
        ok, errs = verify_metadata_integrity(d/"out"/"metadata.json", d/"out"/"source_health_report.json")
        self.assertFalse(ok)
        self.assertIn("metadata_hash_mismatch", errs)

    def test_snapshots_untouched(self):
        d, sd = self._fixture()
        before = sorted(p.name for p in sd.iterdir())
        build_metadata_from_snapshots(sd, generated_at="2026-12-25T00:00:00Z")
        after = sorted(p.name for p in sd.iterdir())
        self.assertEqual(before, after)


class TestSnapshotTrend(unittest.TestCase):
    def test_trend_from_events(self):
        from intelligence_v6.source_health.models import Observation
        from intelligence_v6.source_metadata.publisher import _build_snapshot_trend

        obs_by_source = {
            "s1": [
                Observation("2026-12-23T00:00:00Z", "healthy", source_id="s1"),
                Observation("2026-12-24T00:00:00Z", "failed", source_id="s1"),
            ],
            "s2": [
                Observation("2026-12-23T00:00:00Z", "healthy", source_id="s2"),
            ],
        }
        snapshots = [
            {"timestamp": "2026-12-23T00:00:00Z"},
            {"timestamp": "2026-12-24T00:00:00Z"},
        ]
        trend = _build_snapshot_trend(obs_by_source, snapshots)
        self.assertEqual(len(trend), 2)
        self.assertEqual(trend[0]["healthy"], 2)
        self.assertEqual(trend[0]["failed"], 0)
        self.assertEqual(trend[1]["healthy"], 1)
        self.assertEqual(trend[1]["failed"], 1)

    def test_trend_dict_snapshots(self):
        from intelligence_v6.source_health.models import Observation
        from intelligence_v6.source_metadata.publisher import _build_snapshot_trend

        obs_by_source = {
            "s1": [Observation("2026-12-23T00:00:00Z", "healthy", source_id="s1")],
        }
        snapshots = {
            "2026-12-23T00:00:00Z": {"timestamp": "2026-12-23T00:00:00Z"},
        }
        trend = _build_snapshot_trend(obs_by_source, snapshots)
        self.assertEqual(len(trend), 1)
        self.assertEqual(trend[0]["healthy"], 1)

    def test_trend_empty_when_no_events(self):
        from intelligence_v6.source_metadata.publisher import _build_snapshot_trend
        trend = _build_snapshot_trend({}, [{"timestamp": "2026-12-23T00:00:00Z"}])
        self.assertEqual(trend, [])

if __name__ == "__main__":
    unittest.main()
