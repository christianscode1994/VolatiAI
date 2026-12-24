#!/usr/bin/env python3
# certifi-ca-fix: force urllib to use certifi CA bundle (macOS python.org builds)
try:
    import ssl as _ssl, certifi as _certifi
    _ssl._create_default_https_context = (
        lambda: _ssl.create_default_context(cafile=_certifi.where())
    )
except Exception:
    pass

"""compute_graph.py — correlation graph + cluster detection from history."""
import json, os, sys, math, urllib.request, subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from itertools import combinations
from pathlib import Path
from graph_statistics import pearson, benjamini_hochberg, correlation_pvalue
from graph_temporal import temporal_quality

BASE_DIR = Path(__file__).resolve().parent.parent

BASE = os.environ.get("VOLATIAI_BASE", "https://sector-slow.fourieranalys.workers.dev")
CORR_THRESHOLD = float(os.environ.get("VOLATIAI_CORR_THRESHOLD", "0.8"))
MIN_POINTS = int(os.environ.get("VOLATIAI_MIN_POINTS", "30"))

def fetch_json(url):
    """GET url -> parsed JSON | None. Tries urllib (with UA), then curl."""
    ua = "VolatiAI/1.0 (+https://volatiai.dev)"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read())
    except Exception as e:
        err1 = f"{type(e).__name__}: {str(e)[:100]}"
    out = subprocess.run(
        ["curl", "-sfL", "--max-time", "20", "-A", ua, url],
        capture_output=True, text=True,
    )
    if out.returncode == 0 and out.stdout:
        try:
            return json.loads(out.stdout)
        except ValueError as e:
            print(f"fetch_json: curl ok, bad JSON: {e}", file=sys.stderr)
            return None
    print(f"fetch_json: urllib={err1} curl_rc={out.returncode} "
          f"curl_err={out.stderr.strip()[:100]}", file=sys.stderr)
    return None
    return None

def normalize_ts(t):
    if isinstance(t, (int, float)):
        if t > 1e12: t = t / 1000
        try: return datetime.utcfromtimestamp(t).strftime("%Y-%m-%d")
        except: return None
    if isinstance(t, str): return t[:10]
    return None

def daily_closes(history):
    by_date = {}
    for entry in history:
        d = normalize_ts(entry.get("t"))
        v = entry.get("v")
        if d and isinstance(v, (int, float)):
            by_date[d] = v
    return by_date


def validate_graph(graph):
    nodes=graph["nodes"]
    if len(nodes)!=len(set(nodes)):
        raise ValueError("Duplicate nodes")
    seen=set()
    for e in graph["edges"]:
        a,b=e["a"],e["b"]
        if a not in nodes or b not in nodes or a==b:
            raise ValueError("Invalid edge")
        key=tuple(sorted((a,b)))
        if key in seen:
            raise ValueError("Duplicate edge")
        seen.add(key)
        for k in ("p_value","q_value"):
            if not 0<=e[k]<=1:
                raise ValueError("Invalid probability")
    return True

def compare_graph(graph):
    p=BASE_DIR/"config"/"graph.json"
    if not p.exists():
        return
    old=json.loads(p.read_text())
    print("Previous:",len(old["nodes"]),"nodes,",len(old["edges"]),"edges",file=sys.stderr)
    print("Candidate:",len(graph["nodes"]),"nodes,",len(graph["edges"]),"edges",file=sys.stderr)

def atomic_graph_write(graph):
    import tempfile
    payload=json.dumps(graph,indent=2,allow_nan=False)+"\n"
    targets=[BASE_DIR/"config"/"graph.json",BASE_DIR/"docs"/"graph.json"]
    staged=[]
    try:
        for target in targets:
            with tempfile.NamedTemporaryFile(mode="w",dir=target.parent,delete=False) as f:
                f.write(payload)
                staged.append((Path(f.name),target))
        for tmp,target in staged:
            tmp.replace(target)
    finally:
        for tmp,target in staged:
            if tmp.exists():
                tmp.unlink()


def main():
    latest = fetch_json(f"{BASE}/latest")
    if not latest: sys.exit("/latest unreachable")
    sectors = [r["sector"] for r in latest.get("rows", [])]

    print(f"Fetching {len(sectors)} histories...", file=sys.stderr)
    histories = {}
    with ThreadPoolExecutor(max_workers=20) as ex:
        futures = {ex.submit(fetch_json, f"{BASE}/history/{s}"): s for s in sectors}
        for fut in as_completed(futures):
            s = futures[fut]
            data = fut.result()
            if not data or "history" not in data: continue
            closes = daily_closes(data["history"])
            if len(closes) >= MIN_POINTS:
                histories[s] = closes

    # VOLATIAI_USE_ROLLUP=1: merge persistent history rollup into histories.
    # Rollup (data/graph_history.jsonl) outlives the 31-day KV TTL; Worker
    # values win on overlap, rollup fills the older gap. No-op when unset.
    if os.environ.get("VOLATIAI_USE_ROLLUP", "").lower() in ("1", "true", "yes"):
        try:
            _sdir = str(Path(__file__).resolve().parent)
            if _sdir not in sys.path:
                sys.path.insert(0, _sdir)
            from graph_rollup_merge import merge_rollup_into_histories, report
            _before = {k: dict(v) for k, v in histories.items()}
            histories = merge_rollup_into_histories(histories)
            report(_before, histories)
        except Exception as _e:
            print(f"rollup merge skipped: {_e}", file=sys.stderr)

    print(f"{len(histories)} sectors with {MIN_POINTS}+ daily points", file=sys.stderr)

    names = sorted(histories.keys())
    edges = []
    candidates = []
    for a, b in combinations(names, 2):
        ha, hb = histories[a], histories[b]
        common = sorted(set(ha.keys()) & set(hb.keys()))
        if len(common) < MIN_POINTS: continue
        va = [ha[t] for t in common]
        vb = [hb[t] for t in common]
        ra, rb = [], []
        for i in range(1, len(common)):
            previous_date = datetime.fromisoformat(common[i-1]).date()
            current_date = datetime.fromisoformat(common[i]).date()
            if (current_date - previous_date).days != 1:
                continue
            if va[i-1] == 0 or vb[i-1] == 0:
                continue
            xa = (va[i] - va[i-1]) / abs(va[i-1])
            xb = (vb[i] - vb[i-1]) / abs(vb[i-1])
            if not (math.isfinite(xa) and math.isfinite(xb)):
                continue
            ra.append(xa)
            rb.append(xb)
        if len(ra) < MIN_POINTS:
            continue
        c = pearson(ra, rb)
        if c is not None:
            mid = len(ra) // 2
            c1 = pearson(ra[:mid], rb[:mid])
            c2 = pearson(ra[mid:], rb[mid:])
            stable = (
                c1 is not None and c2 is not None
                and c1 * c2 > 0
                and min(abs(c1), abs(c2)) >= 0.5
            )
            candidates.append({"a": a, "b": b, "corr": c, "n": len(ra), "p_value": correlation_pvalue(c, len(ra)), "stability": min(abs(c1), abs(c2)) if stable else 0.0})

    valid = [x for x in candidates if x["p_value"] is not None]
    qvalues = benjamini_hochberg([x["p_value"] for x in valid])
    for item, q in zip(valid, qvalues):
        if abs(item["corr"]) >= CORR_THRESHOLD and q <= 0.05 and item["stability"] >= 0.5:
            edges.append({"a": item["a"], "b": item["b"], "corr": round(item["corr"], 6), "n": item["n"], "p_value": item["p_value"], "q_value": q, "relation": "statistical_association", "causal": False})

    adj = defaultdict(set)
    for e in edges:
        adj[e["a"]].add(e["b"]); adj[e["b"]].add(e["a"])

    visited = set(); clusters = []
    for node in names:
        if node in visited: continue
        comp = []; stack = [node]
        while stack:
            n = stack.pop()
            if n in visited: continue
            visited.add(n); comp.append(n)
            stack.extend(adj[n] - visited)
        if len(comp) >= 2:
            clusters.append(sorted(comp))

    sector_to_cluster = {}
    for i, c in enumerate(clusters):
        for s in c: sector_to_cluster[s] = f"cluster_{i}"

    docs = BASE_DIR / "docs"; docs.mkdir(exist_ok=True)
    graph = {
        "computed_at": datetime.utcnow().isoformat() + "Z",
        "threshold": CORR_THRESHOLD,
        "min_points": MIN_POINTS,
        "nodes": names,
        "edges": edges,
        "clusters": [{"id": f"cluster_{i}", "members": c} for i, c in enumerate(clusters)],
        "sector_to_cluster": sector_to_cluster,
    }
    validate_graph(graph)
    compare_graph(graph)
    if "--write" not in sys.argv:
        print("DRY RUN: graph artifacts preserved", file=sys.stderr)
        return
    atomic_graph_write(graph)

    print(f"✅ {len(names)} nodes, {len(edges)} edges, {len(clusters)} clusters", file=sys.stderr)
    for c in graph["clusters"]:
        print(f"  {c['id']}: {', '.join(c['members'][:5])}{'...' if len(c['members'])>5 else ''}", file=sys.stderr)

if __name__ == "__main__":
    main()
