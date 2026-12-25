#!/usr/bin/env python3
"""Calibration harness — measure whether the signal engine fires at all.

Reads reports/signal_history.jsonl, computes fire rate over the last N days,
and appends one row to calibration_log.csv per run.

The point: distinguish "engine is quiet by design" from "thresholds never trip".
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

def load_history(path):
    if not path.exists():
        return []
    rows = []
    with path.open() as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"WARN line {i}: not JSON", file=sys.stderr)
    return rows

def pick_key(row, candidates):
    for k in candidates:
        if k in row:
            return k
    return None

def parse_ts(v):
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000 if v > 1e12 else v, timezone.utc)
    return datetime.fromisoformat(str(v).replace("Z", "+00:00"))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--jsonl", default="reports/signal_history.jsonl")
    ap.add_argument("--out", default="calibration_log.csv")
    args = ap.parse_args()

    history = load_history(Path(args.jsonl))
    if not history:
        print(f"No history in {args.jsonl}; nothing to calibrate")
        return 0

    ts_key     = pick_key(history[0], ("timestamp", "ts", "time", "generated_at"))
    sector_key = pick_key(history[0], ("sector", "name", "id"))
    signal_key = pick_key(history[0], ("has_signal", "signal", "fired", "is_signal"))
    print(f"Schema: ts={ts_key} sector={sector_key} signal={signal_key}")
    if not ts_key or not sector_key:
        print("ERROR: cannot identify timestamp/sector fields; abort", file=sys.stderr)
        return 1

    cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    recent = []
    for row in history:
        try:
            dt = parse_ts(row[ts_key])
            if dt >= cutoff:
                recent.append(row)
        except Exception:
            continue

    sector_total = Counter()
    sector_fired = Counter()
    for row in recent:
        s = row.get(sector_key, "unknown")
        sector_total[s] += 1
        if signal_key and row.get(signal_key):
            sector_fired[s] += 1

    rows = sum(sector_total.values())
    fired = sum(sector_fired.values())
    print(f"\n=== {args.days}d window ===")
    print(f"rows: {rows}  signals: {fired}  fire-rate: "
          f"{(100*fired/rows if rows else 0):.2f}%")
    print(f"sectors observed: {len(sector_total)}  sectors firing: "
          f"{sum(1 for v in sector_fired.values() if v)}")

    print("\nTop firing:")
    for s, c in sector_fired.most_common(10):
        t = sector_total[s]
        print(f"  {s}: {c}/{t} ({100*c/t:.1f}%)")

    silent = [s for s in sector_total if sector_fired[s] == 0]
    print(f"\nSilent sectors: {len(silent)}")
    for s in silent[:15]:
        print(f"  {s}")
    if len(silent) > 15:
        print(f"  ... +{len(silent)-15} more")

    # Append to CSV
    out = Path(args.out)
    is_new = not out.exists()
    with out.open("a", newline="") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(["run_at", "window_days", "rows", "signals",
                        "fire_rate_pct", "sectors_observed", "sectors_firing"])
        w.writerow([
            datetime.now(timezone.utc).isoformat(timespec="seconds"),
            args.days, rows, fired,
            f"{100*fired/rows:.2f}" if rows else "0",
            len(sector_total),
            sum(1 for v in sector_fired.values() if v),
        ])
    print(f"\nAppended to {out}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
