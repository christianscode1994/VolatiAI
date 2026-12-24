import sys, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import json

sys.path.insert(0, "scripts")
from graph_rollup_merge import (
    load_rollup, merge_rollup_into_histories, report,
)


class MergeTests(unittest.TestCase):
    def _write_rollup(self, path, rows):
        with open(path, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")

    def test_load_rollup_empty_missing(self):
        self.assertEqual(load_rollup("/tmp/does-not-exist-xyz.jsonl"), {})

    def test_load_rollup_basic(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            self._write_rollup(p, [
                {"sector": "a", "date": "2026-01-01", "value": 10},
                {"sector": "a", "date": "2026-01-02", "value": 11},
            ])
            r = load_rollup(p)
            self.assertEqual(r["a"]["2026-01-01"], 10.0)
            self.assertEqual(len(r["a"]), 2)

    def test_merge_worker_wins_overlap(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            self._write_rollup(p, [
                {"sector": "a", "date": "2026-01-01", "value": 10},
            ])
            merged = merge_rollup_into_histories(
                {"a": {"2026-01-01": 99, "2026-01-02": 20}},
                rollup_path=p,
            )
            self.assertEqual(merged["a"]["2026-01-01"], 99)   # Worker won
            self.assertEqual(merged["a"]["2026-01-02"], 20)   # Worker only
            # Note: no rollup-only dates here since rollup had same day as worker

    def test_merge_fills_gaps(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            self._write_rollup(p, [
                {"sector": "a", "date": "2025-12-30", "value": 5},  # old rollup-only
                {"sector": "a", "date": "2026-01-01", "value": 10},
            ])
            merged = merge_rollup_into_histories(
                {"a": {"2026-01-01": 99}},
                rollup_path=p,
            )
            self.assertEqual(merged["a"], {
                "2025-12-30": 5,
                "2026-01-01": 99,
            })

    def test_merge_preserves_worker_only_sectors(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            self._write_rollup(p, [])
            merged = merge_rollup_into_histories(
                {"b": {"2026-01-01": 42}},
                rollup_path=p,
            )
            self.assertEqual(merged["b"], {"2026-01-01": 42})

    def test_merge_preserves_rollup_only_sectors(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            self._write_rollup(p, [
                {"sector": "c", "date": "2026-01-01", "value": 7},
            ])
            merged = merge_rollup_into_histories({}, rollup_path=p)
            self.assertEqual(merged["c"], {"2026-01-01": 7})

    def test_report_shape(self):
        grew = report({"a": {}}, {"a": {"x": 1, "y": 2}})
        self.assertEqual(grew[0][0], "a")
        self.assertEqual(grew[0][1], 0)
        self.assertEqual(grew[0][2], 2)


if __name__ == "__main__":
    unittest.main()
