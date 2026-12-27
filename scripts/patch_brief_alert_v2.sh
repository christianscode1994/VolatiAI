#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

for f in volatiai_brief.py volatiai_alert.py; do
  python3 - "$f" <<'PY'
import sys
path = sys.argv[1]
src = open(path).read()
if 'readonly=1' in src:
    print(f"{path}: already has readonly=1")
    sys.exit(0)
needle = '{BASE}/{sector}/signal"'
if needle not in src:
    print(f"!! needle not found in {path}: {needle}", file=sys.stderr)
    sys.exit(1)
src = src.replace(needle, '{BASE}/{sector}/signal?readonly=1"')
open(path, 'w').write(src)
print(f"patched {path}")
PY
  python3 -m py_compile "$f"
done

echo "==> verifying"
grep -nE 'readonly=1' volatiai_brief.py volatiai_alert.py
