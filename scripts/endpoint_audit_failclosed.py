#!/usr/bin/env python3
"""Fail-closed filter for upstream_endpoint_candidates.json.

Observed shape:
  {"approved": false,
   "results": [{"sector": "books",
                "entries": [{"file": "...", "url": "..."}, ...],
                "verified": false}, ...],
   "version": 1}

A URL appearing in >50% of sectors is a shared fallback; strip it. Any sector
left with zero specific URLs is marked unresolved (fail-closed).
"""
import json, sys
from collections import Counter

inp, outp = sys.argv[1], sys.argv[2]
raw = json.load(open(inp))


def urls_of(item):
    if not isinstance(item, dict):
        return []
    for key in ("entries", "candidate_endpoints", "endpoints",
                "sources", "urls", "candidates", "items", "records"):
        v = item.get(key)
        if isinstance(v, list):
            return [e["url"] if isinstance(e, dict) and "url" in e else e for e in v]
    for v in item.values():
        if isinstance(v, list) and v and isinstance(v[0], dict) and "url" in v[0]:
            return [e["url"] for e in v]
    return []


def sector_name(item):
    for k in ("sector", "name", "id", "key"):
        if isinstance(item, dict) and item.get(k):
            return item[k]
    return None


def extract(raw):
    if "results" in raw and isinstance(raw["results"], list):
        out = {}
        for item in raw["results"]:
            n = sector_name(item)
            if n and urls_of(item):
                out[n] = item
        if out:
            return out, "results_list"
    if "sectors" in raw and isinstance(raw["sectors"], dict):
        out = {k: v for k, v in raw["sectors"].items()
               if isinstance(v, dict) and urls_of(v)}
        if out:
            return out, "sectors_dict"
    out = {k: v for k, v in raw.items()
           if isinstance(v, dict) and urls_of(v)}
    if out:
        return out, "flat"
    return {}, "unknown"


sectors, mode = extract(raw)
if not sectors:
    raise SystemExit("no sectors found — inspect input manually")
print(f"mode={mode} sectors={len(sectors)}")

counts = Counter()
for sec in sectors.values():
    counts.update(urls_of(sec))

threshold = max(2, len(sectors) // 2)
global_urls = {u for u, c in counts.items() if c > threshold}

for sec in sectors.values():
    before = urls_of(sec)
    kept = [u for u in before if u not in global_urls]
    sec["candidate_endpoints"] = kept
    sec["status"] = "unresolved" if not kept else "candidates"
    sec["global_fallbacks_removed"] = len(before) - len(kept)

if mode == "results_list":
    for item in raw["results"]:
        n = sector_name(item)
        if n in sectors:
            item.update(sectors[n])
    out_obj = raw
elif mode == "sectors_dict":
    raw["sectors"] = sectors
    out_obj = raw
else:
    out_obj = {k: v for k, v in raw.items()
               if isinstance(v, (str, int, float, bool, type(None)))}
    out_obj.update(sectors)

json.dump(out_obj, open(outp, "w"), indent=2, sort_keys=True)
unresolved = sorted(k for k, v in sectors.items() if v["status"] == "unresolved")
print(f"unresolved={len(unresolved)} global_fallbacks={len(global_urls)}")
for u in unresolved:
    print("  UNRESOLVED:", u)
