#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

P=intelligence_v6/source_metadata/publisher.py
[ -f "$P" ] || { echo "!! $P not found"; exit 1; }

if grep -q 'failure_detail' "$P"; then
  echo "==> publisher already carries failure_detail"; exit 0
fi

cp "$P" "$P.bak.$(date +%s)"

python3 - "$P" <<'PY'
import re, sys
path = sys.argv[1]
src = open(path).read()

# Show the observations_from_snapshot function so we know where to patch
m = re.search(r'^def\s+observations_from_snapshot\b', src, re.M)
if not m:
    print("!! observations_from_snapshot not found", file=sys.stderr); sys.exit(1)

# Locate the dict/yield within that function
start = m.end()
# find first occurrence of `"state":` after start (likely a dict literal)
d = re.search(r'"state"\s*:\s*([^\n,]+),', src[start:], re.M)
if not d:
    print("!! no '\"state\":' literal found after def", file=sys.stderr); sys.exit(1)

pos = start + d.end()

# Insert `failure_detail` extraction on the same dict, if absent
insertion = (
    '\n            "failure_detail": (item.get("failure_detail") or None),'
)

# Only insert if not present
if 'failure_detail' not in src[pos-200:pos+400]:
    src = src[:pos] + insertion + src[pos:]
open(path, 'w').write(src)
print("patched publisher: failure_detail passed through observations")
PY

python3 -m py_compile "$P" || { echo "!! syntax error"; exit 1; }
echo "==> syntax ok"
