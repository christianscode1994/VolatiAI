#!/usr/bin/env python3
"""Backtest published graph edges against the rollup store.

True out-of-sample split needs >=60 days per sector (30 train / 30 test).
Current rollup averages 30 days per sector, so this runs:
  - half-split: correlation on first half vs second half
  - leave-one-out: correlation with each single day removed
  - classification: holds / fragile / regime_change / broken

Reads:  data/graph_history.jsonl
        config/graph.json
Writes: data/graph_backtest.json
"""
import json, math, sys
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, "scripts")
from graph_statistics import pearson, correlation_pvalue

ROLLUP = Path("data/graph_history.jsonl")
GRAPH = Path("config/graph.json")
OUT = Path("data/graph_backtest.json")

MIN_HALF = 10        # per-half delta count for half-split
MIN_LOO = 15         # delta count minimum to run leave-one-out
THRESHOLD = 0.5      # |r| needed to consider "holds"


def load_rollup():
    out = {}
    for line in ROLLUP.read_text().splitlines():
        if not line.strip(): continue
        r = json.loads(line)
        out.setdefault(r["sector"], {})[r["date"]] = float(r["value"])
    return out


def compute_deltas(hist_a, hist_b):
    """Consecutive-day delta pairs (same logic as compute_graph.py)."""
    common = sorted(set(hist_a) & set(hist_b))
    ra, rb = [], []
    for i in range(1, len(common)):
        try:
            d1 = date.fromisoformat(common[i-1])
            d2 = date.fromisoformat(common[i])
        except ValueError:
            continue
        if (d2 - d1).days != 1: continue
        va0, va1 = hist_a[common[i-1]], hist_a[common[i]]
        vb0, vb1 = hist_b[common[i-1]], hist_b[common[i]]
        if va0 == 0 or vb0 == 0: continue
        xa = (va1 - va0) / abs(va0)
        xb = (vb1 - vb0) / abs(vb0)
        if not (math.isfinite(xa) and math.isfinite(xb)): continue
        ra.append(xa); rb.append(xb)
    return ra, rb


def analyze_edge(hist_a, hist_b, original_corr=None):
    ra, rb = compute_deltas(hist_a, hist_b)
    n = len(ra)
    if n < MIN_HALF * 2:
        return {"status": "insufficient_data",
                "n_deltas": n,
                "days_a": len(hist_a), "days_b": len(hist_b)}

    r_full = pearson(ra, rb)
    if r_full is None:
        return {"status": "insufficient_data", "n_deltas": n}

    mid = n // 2
    r_early = pearson(ra[:mid], rb[:mid])
    r_late = pearson(ra[mid:], rb[mid:])

    # leave-one-out (skip if too many deltas — O(n^2) is fine for n<=40)
    loo_min = loo_std = None
    if n <= 40:
        loos = []
        for i in range(n):
            ra2 = ra[:i] + ra[i+1:]
            rb2 = rb[:i] + rb[i+1:]
            r = pearson(ra2, rb2)
            if r is not None: loos.append(r)
        if loos:
            mean_loo = sum(loos) / len(loos)
            loo_std = (sum((x - mean_loo) ** 2 for x in loos) / len(loos)) ** 0.5
            loo_min = min(abs(x) for x in loos)

    out = {
        "n_deltas": n,
        "r_full": round(r_full, 4),
        "r_early": round(r_early, 4) if r_early is not None else None,
        "r_late": round(r_late, 4) if r_late is not None else None,
        "half_change": round(r_late - r_early, 4) if (r_early is not None and r_late is not None) else None,
        "sign_flip_half": (r_early * r_late < 0) if (r_early is not None and r_late is not None) else None,
        "loo_std": round(loo_std, 4) if loo_std is not None else None,
        "loo_min_abs": round(loo_min, 4) if loo_min is not None else None,
    }

    # classification
    if out["sign_flip_half"]:
        out["status"] = "regime_change"
    elif out["r_late"] is not None and abs(out["r_late"]) >= THRESHOLD:
        if loo_min is not None and loo_min >= 0.5:
            out["status"] = "holds"
        else:
            out["status"] = "fragile"
    else:
        out["status"] = "broken"

    if original_corr is not None:
        out["original_corr"] = original_corr
    return out


def main():
    rollup = load_rollup()
    graph = json.loads(GRAPH.read_text())
    edges = graph.get("edges", [])

    print(f"Rollup: {len(rollup)} sectors, {sum(len(v) for v in rollup.values())} rows")
    print(f"Published edges: {len(edges)}")
    print(f"Note: sectors with exactly 30 days yield 29 deltas (< 30 required by analyze_lagged)")
    print()

    results = []
    for e in edges:
        a, b = e["a"], e["b"]
        if a not in rollup or b not in rollup:
            results.append({"a": a, "b": b, "status": "missing_data"})
            continue
        r = analyze_edge(rollup[a], rollup[b], e.get("corr"))
        r["a"], r["b"] = a, b
        results.append(r)

    tally = {}
    for r in results:
        s = r.get("status", "unknown")
        tally[s] = tally.get(s, 0) + 1

    print("=== Backtest Summary ===")
    for s, n in sorted(tally.items(), key=lambda t: -t[1]):
        print(f"  {s}: {n}")

    analyzed = sum(v for k, v in tally.items()
                   if k not in ("missing_data", "insufficient_data"))
    if analyzed:
        holds = tally.get("holds", 0) + tally.get("fragile", 0)
        print(f"\nAnalyzed: {analyzed}/{len(edges)} edges")
        print(f"  Holds (LOO min_abs >= 0.5):  {tally.get('holds', 0)}")
        print(f"  Fragile (LOO drops below):   {tally.get('fragile', 0)}")
        print(f"  Regime change (sign flip):   {tally.get('regime_change', 0)}")
        print(f"  Broken (|r_late| < 0.5):     {tally.get('broken', 0)}")
        print(f"  Precision:                   {holds / analyzed:.1%}")

    # Note on regime changes explicitly
    regimes = [r for r in results if r.get("status") == "regime_change"]
    if regimes:
        print(f"\n=== Regime changes ({len(regimes)}) ===")
        for r in regimes:
            print(f"  {r['a']} x {r['b']}: r_early={r['r_early']:+.3f} → r_late={r['r_late']:+.3f}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "sector_count": len(rollup),
        "edge_count": len(edges),
        "tally": tally,
        "results": results,
    }, indent=2))
    print(f"\nWrote {OUT}")


if __name__ == "__main__":
    main()
