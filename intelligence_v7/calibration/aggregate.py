"""Aggregate outcomes.jsonl into per-sector precision files."""
from __future__ import annotations
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
OUTCOMES = REPO / "reputation/outcomes.jsonl"
PRECISION_DIR = REPO / "reputation/precision"


def wilson_lower(hit: int, n: int, z: float = 1.96) -> float | None:
    """95% Wilson lower bound on precision. Handles small n correctly."""
    if n == 0:
        return None
    p = hit / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    lo = (centre - margin) / denom
    return max(0.0, min(1.0, lo))


def main():
    if not OUTCOMES.exists() or OUTCOMES.stat().st_size == 0:
        print("no outcomes yet — writing empty _global.json")
        PRECISION_DIR.mkdir(parents=True, exist_ok=True)
        empty = {
            "schema": "volatiai.precision.v1",
            "scope": "global",
            "updated_at": int(datetime.now(timezone.utc).timestamp() * 1000),
            "by_signal_type": {},
            "overall": {"n": 0, "hit": 0, "miss": 0, "inconclusive": 0,
                        "precision": None, "wilson_lower_95": None},
        }
        (PRECISION_DIR / "_global.json").write_text(json.dumps(empty, indent=2) + "\n")
        return 0
    PRECISION_DIR.mkdir(parents=True, exist_ok=True)

    by_sector_type = defaultdict(lambda: {"hit": 0, "miss": 0, "inconclusive": 0,
                                           "changes": [], "last_hit_at": None})
    by_sector_overall = defaultdict(lambda: {"hit": 0, "miss": 0, "inconclusive": 0})
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)

    for line in OUTCOMES.read_text().splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        sector = r.get("sector"); stype = r.get("signal_type") or "unknown"
        outcome = r.get("outcome")
        if not sector or outcome not in ("hit", "miss", "inconclusive"):
            continue
        bucket = by_sector_type[(sector, stype)]
        bucket[outcome] += 1
        if outcome == "hit" and r.get("actual_change_pct") is not None:
            bucket["changes"].append(r["actual_change_pct"])
            bucket["last_hit_at"] = r.get("scored_at")
        by_sector_overall[sector][outcome] += 1

    sectors_touched = {s for (s, _) in by_sector_type.keys()}
    for sector in sectors_touched:
        out = {"schema": "volatiai.precision.v1", "sector": sector,
               "updated_at": now_ms, "by_signal_type": {}, "overall": {}}
        for (s, stype), b in by_sector_type.items():
            if s != sector: continue
            n_decided = b["hit"] + b["miss"]
            precision = (b["hit"] / n_decided) if n_decided else None
            out["by_signal_type"][stype] = {
                "n": b["hit"] + b["miss"] + b["inconclusive"],
                "hit": b["hit"], "miss": b["miss"], "inconclusive": b["inconclusive"],
                "precision": precision,
                "wilson_lower_95": wilson_lower(b["hit"], n_decided),
                "avg_actual_change_pct": (sum(b["changes"]) / len(b["changes"]))
                                          if b["changes"] else None,
                "last_hit_at": b["last_hit_at"],
            }
        o = by_sector_overall[sector]
        n_decided = o["hit"] + o["miss"]
        out["overall"] = {
            "n": o["hit"] + o["miss"] + o["inconclusive"],
            "hit": o["hit"], "miss": o["miss"], "inconclusive": o["inconclusive"],
            "precision": (o["hit"] / n_decided) if n_decided else None,
            "wilson_lower_95": wilson_lower(o["hit"], n_decided),
        }
        p = PRECISION_DIR / f"{sector}.json"
        p.write_text(json.dumps(out, indent=2) + "\n")

    # Global aggregation — needed when per-sector data is sparse
    global_by_type = defaultdict(lambda: {"hit": 0, "miss": 0, "inconclusive": 0,
                                           "changes": [], "last_hit_at": None})
    global_overall = {"hit": 0, "miss": 0, "inconclusive": 0}
    for line in OUTCOMES.read_text().splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        outcome = r.get("outcome")
        if outcome not in ("hit", "miss", "inconclusive"):
            continue
        stype = r.get("signal_type") or "unknown"
        bucket = global_by_type[stype]
        bucket[outcome] += 1
        if outcome == "hit" and r.get("actual_change_pct") is not None:
            bucket["changes"].append(r["actual_change_pct"])
            bucket["last_hit_at"] = r.get("scored_at")
        global_overall[outcome] += 1

    global_out = {
        "schema": "volatiai.precision.v1",
        "scope": "global",
        "updated_at": now_ms,
        "by_signal_type": {},
        "overall": {},
    }
    for stype, b in global_by_type.items():
        n_decided = b["hit"] + b["miss"]
        global_out["by_signal_type"][stype] = {
            "n": b["hit"] + b["miss"] + b["inconclusive"],
            "hit": b["hit"], "miss": b["miss"], "inconclusive": b["inconclusive"],
            "precision": (b["hit"] / n_decided) if n_decided else None,
            "wilson_lower_95": wilson_lower(b["hit"], n_decided),
            "avg_actual_change_pct": (sum(b["changes"]) / len(b["changes"]))
                                      if b["changes"] else None,
            "last_hit_at": b["last_hit_at"],
        }
    n_decided = global_overall["hit"] + global_overall["miss"]
    global_out["overall"] = {
        "n": sum(global_overall.values()),
        "hit": global_overall["hit"], "miss": global_overall["miss"],
        "inconclusive": global_overall["inconclusive"],
        "precision": (global_overall["hit"] / n_decided) if n_decided else None,
        "wilson_lower_95": wilson_lower(global_overall["hit"], n_decided),
    }
    (PRECISION_DIR / "_global.json").write_text(json.dumps(global_out, indent=2) + "\n")

    print(f"wrote precision for {len(sectors_touched)} sectors + global -> {PRECISION_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
