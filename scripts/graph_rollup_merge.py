"""Merge persistent rollup into freshly-fetched histories.

Rollup (data/graph_history.jsonl) has more history than the 31-day KV TTL.
Merge strategy:
  - Dates in both -> Worker wins (fresher value).
  - Dates only in rollup -> rollup fills gap.
  - Dates only in Worker -> Worker only.

Result: per-sector date coverage = union; Worker has priority on overlap.
"""
import json
from collections import defaultdict
from pathlib import Path

DEFAULT_ROLLUP = Path("data/graph_history.jsonl")


def load_rollup(path=DEFAULT_ROLLUP):
    """{sector: {date_str: float}} from JSONL. Empty dict if file missing."""
    out = defaultdict(dict)
    p = Path(path)
    if not p.exists():
        return {}
    for line in p.read_text().splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            out[row["sector"]][row["date"]] = float(row["value"])
        except (ValueError, KeyError, TypeError):
            continue
    return dict(out)


def merge_rollup_into_histories(histories, rollup_path=DEFAULT_ROLLUP):
    """Merge rollup into histories. Worker priority on overlap.

    Args:
        histories: {sector: {date_str: close}} from compute_graph fetch loop
        rollup_path: JSONL path
    Returns:
        New dict; each sector's close history length >= input.
    """
    rollup = load_rollup(rollup_path)
    all_sectors = set(histories) | set(rollup)
    merged = {}
    for sector in all_sectors:
        worker_hist = dict(histories.get(sector) or {})
        rollup_hist = rollup.get(sector, {})
        combined = dict(rollup_hist)
        combined.update(worker_hist)   # Worker wins on overlap
        merged[sector] = combined
    return merged


def report(histories_before, histories_after):
    """Print per-sector growth summary (top 10 growers)."""
    grew = []
    for s, h in histories_after.items():
        before = len(histories_before.get(s, {}))
        after = len(h)
        if after > before:
            grew.append((s, before, after))
    grew.sort(key=lambda t: -(t[2] - t[1]))
    total_before = sum(len(h) for h in histories_before.values())
    total_after = sum(len(h) for h in histories_after.values())
    print(f"Rollup merge: {total_before} -> {total_after} data points "
          f"({total_after - total_before:+d})")
    if grew:
        print(f"Top growers ({len(grew)} sectors changed):")
        for s, b, a in grew[:10]:
            print(f"  {s}: {b} -> {a} (+{a - b})")
    return grew
