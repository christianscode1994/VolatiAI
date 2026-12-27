#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

F=intelligence_v6/publication/baseline.py
grep -q "CalledProcessError" "$F" && { echo "already uses CalledProcessError"; exit 0; }

cp "$F" "$F.bak.$(date +%s)"
python3 - "$F" <<'PY'
import sys
path = sys.argv[1]
src = open(path).read()
old = "raise ValueError('missing git_commit')"
new = ("raise subprocess.CalledProcessError(128, "
       "['git', 'show', f'{_gc}:data/metadata.json'])")
if old not in src:
    print("!! ValueError line not found", file=sys.stderr); sys.exit(1)
open(path, "w").write(src.replace(old, new, 1))
print("patched: ValueError -> CalledProcessError")
PY
python3 -m py_compile "$F" && echo "syntax ok"
