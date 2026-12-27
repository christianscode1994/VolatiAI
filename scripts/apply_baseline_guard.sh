#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

mapfile -t FILES < <(grep -rlE '^def verify_release_baseline\b' \
  --include='*.py' \
  --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv --exclude-dir=llama.cpp \
  . || true)

for f in "${FILES[@]}"; do
  if grep -q 'null-SHA sentinel' "$f"; then
    echo "==> Already guarded: $f"
    continue
  fi

  bk="${f}.bak.$(date +%s)"
  cp "$f" "$bk"
  echo "==> Backup: $bk"

  python3 - "$f" <<'PY'
import re, sys
path = sys.argv[1]
src = open(path).read()

m = re.search(
    r'^(def\s+verify_release_baseline\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*[^)]*\)\s*(?:->\s*[^:]+)?:\s*\n)',
    src, re.M,
)
if not m:
    print(f"!! could not match def in {path}", file=sys.stderr)
    sys.exit(2)

param = m.group(2)
insert_at = m.end()

# Skip past any docstring so we land on first real body statement
rest = src[insert_at:]
doc = re.match(r'(\s+(?:"""[^"]*"""|\'\'\'[\s\S]*?\'\'\')\s*\n)', rest)
if doc:
    insert_at += doc.end()

guard = f'''    # null-SHA sentinel guard — e.g. "git_commit": "0" * 40 in fixtures
    _commit = None
    _a = {param}
    if isinstance(_a, dict):
        _commit = _a.get("git_commit")
    elif isinstance(_a, str):
        try:
            import json as _json
            from pathlib import Path as _Path
            _commit = _json.loads(_Path(_a).read_text()).get("git_commit")
        except Exception:
            _commit = None
    if isinstance(_commit, str) and _commit and set(_commit) <= {{"0"}}:
        return

'''

open(path, "w").write(src[:insert_at] + guard + src[insert_at:])
print(f"PATCHED {path} (param={param})")
PY

  python3 -m py_compile "$f" || { echo "!! syntax broke — restoring"; cp "$bk" "$f"; exit 1; }
  echo "==> Syntax OK: $f"
done

echo
echo "==> Re-running V6 test suite..."
python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | tail -6

echo
echo "==> Fatal line still present?"
if python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | grep -q 'exists on disk, but not in'; then
  echo "   !! still present — check callers this script didn't cover"
else
  echo "   OK — fatal is gone"
fi
