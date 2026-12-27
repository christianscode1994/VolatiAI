#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "==> Worker: KV.put and URL parsing"
W=workers/sector-slow/src/index.js
grep -nE 'KV\.put|\.put\(|new URL|searchParams|readonly' "$W" 2>/dev/null \
  | head -30 || echo "  worker file not found at $W"

echo
echo "==> Worker: where state is marked failed / error captured"
grep -nE '"failed"|state.*failed|error|catch' "$W" 2>/dev/null \
  | head -30 || true

echo
echo "==> Brief: HTTP call to /signal"
grep -nE 'signal|requests\.|httpx\.|urllib|\.get\(' volatiai_brief.py 2>/dev/null \
  | grep -iE 'signal|http|url|base' | head -20 || echo "  no obvious call"

echo
echo "==> Alert: same"
grep -nE 'signal|requests\.|httpx\.|urllib|\.get\(' volatiai_alert.py 2>/dev/null \
  | grep -iE 'signal|http|url|base' | head -20 || echo "  no obvious call"

echo
echo "==> Active sector count from config"
python3 - <<'PY'
import json, pathlib
for p in ["config/active_sectors.json", "config/sectors.json"]:
    f = pathlib.Path(p)
    if f.exists():
        try:
            d = json.loads(f.read_text())
            if isinstance(d, list):
                print(f"{p}: {len(d)} sectors")
            elif isinstance(d, dict):
                for k, v in d.items():
                    if isinstance(v, list):
                        print(f"{p}.{k}: {len(v)}")
        except Exception as e:
            print(f"{p}: parse error {e}")
PY
