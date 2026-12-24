#!/usr/bin/env python3
"""Cross-sector edge discovery on the persistent rollup store.

Finds edges connecting DIFFERENT graph clusters (e.g. crypto x dev tools)
that the current 31-day pipeline misses. Uses analyze_lagged (type-aware
deltas + lag scan) and partial_correlation (controls for shared confounders).

Reads:  data/graph_history.jsonl   (59 days, 129 sectors)
        config/graph.json          (sector -> cluster)
        config/graph_metric_registry.json (types)
Writes: data/cross_sector_discovery.json

Usage:
    python3 scripts/discover_cross_sector.py
    python3 scripts/discover_cross_sector.py --min-corr 0.5 --max-lag 3 --top 40
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, "scripts")
from graph_v3_ext import analyze_lagged, partial_correlation

ROLLUP = Path("data/graph_history.jsonl")
GRAPH = Path("config/graph.json")
REGISTRY = Path("config/graph_metric_registry.json")
OUT = Path("data/cross_sector_discovery.json")


def load_rollup():
    out = {}
    for line in ROLLUP.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        out.setdefault(r["sector"], {})[r["date"]] = float(r["value"])
    return out


def load_json(p):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-corr", type=float, default=0.5)
    ap.add_argument("--min-partial", type=float, default=0.4)
    ap.add_argument("--max-lag", type=int, default=3)
    ap.add_argument("--min-days", type=int, default=30)
    ap.add_argument("--top", type=int, default=40)
    args = ap.parse_args()

    rollup = load_rollup()
    graph = load_json(GRAPH)
    reg = load_json(REGISTRY).get("metrics", {})
    s2c = graph.get("sector_to_cluster", {})

    sectors = sorted(s for s, h in rollup.items() if len(h) >= args.min_days)
    print(f"Rollup: {len(rollup)} sectors, {len(sectors)} with >={args.min_days} days", file=sys.stderr)

    print(f"Computing analyze_lagged for all pairs (max_lag={args.max_lag})...", file=sys.stderr)
    cand = {}
    for i, a in enumerate(sectors):
        for b in sectors[i+1:]:
            ta = (reg.get(a) or {}).get("type", "price")
            tb = (reg.get(b) or {}).get("type", "price")
            r = analyze_lagged(rollup[a], rollup[b], ta, tb, max_lag=args.max_lag)
            if r:
                cand[(a, b)] = r
    print(f"Computed: {len(cand)} pairs", file=sys.stderr)

    # Corr matrix (both directions) for partial_correlation
    corr = {}
    for (a, b), r in cand.items():
        corr[(a, b)] = r["corr"]
        corr[(b, a)] = r["corr"]

    # Cross-cluster pairs above correlation threshold
    cross = []
    for (a, b), r in cand.items():
        ca, cb = s2c.get(a), s2c.get(b)
        if not ca or not cb or ca == cb:
            continue
        if abs(r["corr"]) < args.min_corr:
            continue
        cross.append((a, b, r))
    cross.sort(key=lambda t: -abs(t[2]["corr"]))
    print(f"Cross-cluster candidates (|r|>={args.min_corr}): {len(cross)}", file=sys.stderr)

    results = []
    for a, b, r in cross[:args.top]:
        # Find strongest shared confounder (|r| >= 0.5 with both)
        best_c, best_score = None, 0.0
        for c in sectors:
            if c in (a, b):
                continue
            rac = corr.get((a, c))
            rbc = corr.get((b, c))
            if rac is None or rbc is None:
                continue
            if abs(rac) >= 0.5 and abs(rbc) >= 0.5:
                score = min(abs(rac), abs(rbc))
                if score > best_score:
                    best_score, best_c = score, c

        r_partial = None
        if best_c:
            r_partial = partial_correlation(
                r["corr"], corr[(a, best_c)], corr[(b, best_c)]
            )

        if r_partial is None:
            verdict = "unconfounded"
        elif abs(r_partial) >= args.min_partial:
            verdict = "real"
        else:
            verdict = "spurious"

        results.append({
            "a": a, "b": b,
            "corr": round(r["corr"], 4),
            "lag": r.get("lag", 0),
            "n": r.get("n", 0),
            "p_value": r.get("p_value"),
            "confounder": best_c,
            "partial_corr": round(r_partial, 4) if r_partial is not None else None,
            "verdict": verdict,
            "cluster_a": s2c.get(a),
            "cluster_b": s2c.get(b),
        })

    print(f"\n=== Top {args.top} cross-cluster edges ===")
    for r in results:
        pc = f"{r['partial_corr']:+.3f}" if r["partial_corr"] is not None else "  n/a"
        cf = f"via {r['confounder']}" if r["confounder"] else "(no confounder)"
        print(f"  r={r['corr']:+.3f} partial={pc} lag={r['lag']} "
              f"{r['a']} x {r['b']} [{r['verdict']}] {cf}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "sector_count": len(sectors),
        "pair_count": len(cand),
        "cross_cluster_candidates": len(cross),
        "results": results,
    }, indent=2))
    print(f"\nWrote {OUT}")

    tally = {}
    for r in results:
        tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
    print("\n=== Summary ===")
    for k, v in sorted(tally.items(), key=lambda t: -t[1]):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
