#!/usr/bin/env python3
"""Probe workers to discover /signal endpoints.

Tries three URL patterns per sector, writes the working ones to
config/notifier_endpoints.json. Existing entries are preserved.
"""
import argparse
import concurrent.futures
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

UA = "VolatiAI-Discovery/1.0 (+https://volatiai.dev)"
SHARED = "https://sector-slow.fourieranalys.workers.dev"

def candidates(sector):
    first = sector.split("-")[0]
    return [
        f"{SHARED}/{sector}/signal",
        f"https://sector-{first}.fourieranalys.workers.dev/signal",
        f"https://sector-{sector}.fourieranalys.workers.dev/signal",
    ]

def probe(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read())
            return r.status, isinstance(data, dict) and "sector" in data
    except urllib.error.HTTPError as e:
        return e.code, False
    except Exception:
        return 0, False

def find(sector):
    for url in candidates(sector):
        code, ok = probe(url)
        if code == 200 and ok:
            return url
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sectors", default="config/active_sectors.json")
    ap.add_argument("--out", default="config/notifier_endpoints.json")
    ap.add_argument("--workers", type=int, default=20)
    args = ap.parse_args()

    p = Path(args.sectors)
    if not p.exists():
        print(f"ERROR: {p} not found", file=sys.stderr); return 1
    sectors = json.loads(p.read_text())
    if isinstance(sectors, dict):
        sectors = list(sectors.keys())
    print(f"Probing {len(sectors)} sectors (workers={args.workers})...")

    out = Path(args.out)
    existing = {}
    if out.exists():
        try: existing = json.loads(out.read_text())
        except Exception: pass

    found = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(find, s): s for s in sectors}
        for i, f in enumerate(concurrent.futures.as_completed(futs), 1):
            s = futs[f]
            try: url = f.result()
            except Exception as e:
                print(f"  {s}: err {e}", file=sys.stderr); continue
            if url:
                found[s] = url
                print(f"  ✓ {s} → {url}")
            if i % 25 == 0:
                print(f"  ... {i}/{len(sectors)}, {len(found)} found")

    merged = dict(existing)
    for s, u in found.items():
        merged.setdefault(s, u)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(merged, indent=2, sort_keys=True) + "\n")
    print(f"\nWrote {len(merged)} endpoints to {out} "
          f"(prev {len(existing)}, new {len(found)})")
    return 0

if __name__ == "__main__":
    sys.exit(main())
