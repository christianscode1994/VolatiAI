#!/usr/bin/env python3
"""Enrich published graph edges with lag, partial_corr, and backtest metadata.

Inputs:
  config/graph.json              (published graph — read-only)
  data/graph_history.jsonl       (rollup store)
  data/graph_backtest.json       (from graph_backtest.py — optional)
  config/graph_metric_registry.json (sector types)

Output:
  data/graph_enriched.json

Enrichment is ADDITIVE — original edge fields are preserved.
"""
import json, math, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, "scripts")
from graph_statistics import pearson
from graph_v3_ext import analyze_lagged, partial_correlation

ROLLUP = Path("data/graph_history.jsonl")
GRAPH = Path("config/graph.json")
BACKTEST = Path("data/graph_backtest.json")
REGISTRY = Path("config/graph_metric_registry.json")
OUT = Path("data/graph_enriched.json")


def load_rollup():
    out = {}
    for line in ROLLUP.read_text().splitlines():
        if not line.strip(): continue
        r = json.loads(line)
        out.setdefault(r["sector"], {})[r["date"]] = float(r["value"])
    return out


def deltas(hist_a, hist_b):
    common = sorted(set(hist_a) & set(hist_b))
    ra, rb = [], []
    for i in range(1, len(common)):
        try:
            d1, d2 = date.fromisoformat(common[i-1]), date.fromisoformat(common[i])
        except ValueError:
            continue
        if (d2 - d1).days != 1: continue
        va0, va1 = hist_a[common[i-1]], hist_a[common[i]]
        vb0, vb1 = hist_b[common[i-1]], hist_b[common[i]]
        if va0 == 0 or vb0 == 0: continue
        xa = (va1 - va0) / abs(va0)
        xb = (vb1 - vb0) / abs(vb0)
        if math.isfinite(xa) and math.isfinite(xb):
            ra.append(xa); rb.append(xb)
    return ra, rb


def main():
    rollup = load_rollup()
    graph = json.loads(GRAPH.read_text())
    reg = json.loads(REGISTRY.read_text()).get("metrics", {}) if REGISTRY.exists() else {}

    bt = {}
    if BACKTEST.exists():
        for r in json.loads(BACKTEST.read_text()).get("results", []):
            bt[(r["a"], r["b"])] = r

    # Sectors with enough days to serve as confounders
    confounders = [s for s, h in rollup.items() if len(h) >= 31]
    print(f"Confounder pool: {len(confounders)} sectors with >=31 days")

    def get_corr(a, b):
        if a not in rollup or b not in rollup:
            return None
        ra, rb = deltas(rollup[a], rollup[b])
        if len(ra) < 10: return None
        return pearson(ra, rb)

    # Cache correlations lazily
    corr_cache = {}
    def cached_corr(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in corr_cache:
            corr_cache[key] = get_corr(a, b)
        return corr_cache[key]

    enriched_edges = []
    n_partial_filled = 0
    n_lag_filled = 0

    for e in graph.get("edges", []):
        a, b = e["a"], e["b"]
        ne = dict(e)  # preserve original fields

        # lag/lead
        if a in rollup and b in rollup:
            ta = (reg.get(a) or {}).get("type", "price")
            tb = (reg.get(b) or {}).get("type", "price")
            lagged = analyze_lagged(rollup[a], rollup[b], ta, tb, max_lag=3)
            if lagged:
                ne["best_lag"] = lagged.get("lag", 0)
                ne["best_lag_corr"] = round(lagged["corr"], 4)
                ne["lag_corrs"] = {str(k): v for k, v in lagged.get("all_lags", {}).items()}
                n_lag_filled += 1

        # strongest shared confounder
        r_ab = cached_corr(a, b)
        if r_ab is not None:
            best_c, best_score = None, 0.0
            for c in confounders:
                if c in (a, b): continue
                r_ac = cached_corr(a, c)
                r_bc = cached_corr(b, c)
                if r_ac is None or r_bc is None: continue
                if abs(r_ac) >= 0.5 and abs(r_bc) >= 0.5:
                    sc = min(abs(r_ac), abs(r_bc))
                    if sc > best_score:
                        best_score, best_c = sc, c
            if best_c:
                pc = partial_correlation(
                    r_ab, cached_corr(a, best_c), cached_corr(b, best_c)
                )
                if pc is not None:
                    ne["confounder"] = best_c
                    ne["partial_corr"] = round(pc, 4)
                    n_partial_filled += 1

        # backtest
        if (a, b) in bt:
            btr = bt[(a, b)]
            ne["backtest_status"] = btr.get("status", "unknown")
            for k in ("r_early", "r_late", "half_change", "loo_min_abs", "loo_std"):
                if k in btr and btr[k] is not None:
                    ne[k] = btr[k]

        enriched_edges.append(ne)

    result = dict(graph)
    result["edges"] = enriched_edges
    result["enrichment"] = {
        "source_rollup": str(ROLLUP),
        "backtest_source": str(BACKTEST) if BACKTEST.exists() else None,
        "confounder_pool": len(confounders),
        "notes": [
            "best_lag: 0 = same-day; positive = a leads b; negative = b leads a",
            "partial_corr: correlation after controlling for 'confounder' sector",
            "backtest_status: holds / fragile / regime_change / broken / insufficient_data",
        ],
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2))
    print(f"Wrote {OUT}")
    print(f"  Edges enriched: {len(enriched_edges)}")
    print(f"  With lag analysis: {n_lag_filled}")
    print(f"  With partial corr: {n_partial_filled}")


if __name__ == "__main__":
    main()
