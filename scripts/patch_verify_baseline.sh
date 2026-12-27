#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

FILE=$(grep -rl '^def verify_baseline\b' intelligence_v6/ --include='*.py' | head -1)
if [ -z "$FILE" ]; then
  echo "!! verify_baseline not found" >&2
  exit 1
fi
echo "==> verify_baseline lives in: $FILE"

# Show the function + any git invocations, so we see what we're patching
echo
echo "=== function body (numbered) ==="
line=$(grep -nE '^def verify_baseline\b' "$FILE" | head -1 | cut -d: -f1)
end=$(awk -v s="$line" 'NR>s && /^(def |class )/{print NR-1; exit} END{print NR}' "$FILE")
sed -n "${line},${end}p" "$FILE" | nl -ba -v"$line"

echo
echo "=== git / subprocess / sentinel references in $FILE ==="
grep -nE 'subprocess|"git"|git show|git_commit|0.{0,3}40|:data/metadata' "$FILE" || true

# Idempotency: skip if already guarded
if grep -q 'null git_commit' "$FILE"; then
  echo
  echo "==> Already patched (found 'null git_commit' marker)"
  exit 0
fi

cp "$FILE" "$FILE.bak.$(date +%s)"

python3 - "$FILE" <<'PY'
import re, sys
path = sys.argv[1]
src = open(path).read()

m = re.search(
    r'^(def\s+verify_baseline\s*\([^)]*\)\s*(?:->\s*[^:]+)?\s*:\s*\n)',
    src, re.M,
)
if not m:
    print("!! def verify_baseline not matched", file=sys.stderr); sys.exit(2)

# Insert immediately after any leading docstring, then look for the first
# assignment that reads git_commit; place the guard right after it.
body_start = m.end()
rest = src[body_start:]
doc = re.match(r'(\s+(?:"""[^"]*"""|\'\'\'[\s\S]*?\'\'\')\s*\n)', rest)
if doc:
    body_start += doc.end()

after = src[body_start:]

# Try to find the assignment that reads git_commit
g = re.search(r'^([ \t]+)(git_commit\s*=\s*[^\n]+\n)', after, re.M)
if g:
    indent = g.group(1)
    insert_pos = body_start + g.end()
    marker = f"{indent}# null git_commit sentinel guard — fixtures pass '0' * 40\n"
    marker += f"{indent}if not git_commit or set(git_commit) <= {{'0'}}:\n"
    marker += f"{indent}    raise ValueError('missing git_commit')\n"
else:
    # Fallback: put guard at very start of body, reading from first arg name
    arg = re.match(r'\s*def\s+verify_baseline\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)', src[m.start():]).group(1)
    indent = "    "
    insert_pos = body_start
    marker = f"{indent}# null git_commit sentinel guard — fixtures pass '0' * 40\n"
    marker += f"{indent}import json as _json\n"
    marker += f"{indent}from pathlib import Path as _Path\n"
    marker += f"{indent}try:\n"
    marker += f"{indent}    _payload = _json.loads(_Path({arg}).read_text(encoding='utf-8'))\n"
    marker += f"{indent}except Exception:\n"
    marker += f"{indent}    _payload = {{}}\n"
    marker += f"{indent}_gc = _payload.get('git_commit') if isinstance(_payload, dict) else None\n"
    marker += f"{indent}if isinstance(_gc, str) and set(_gc) <= {{'0'}}:\n"
    marker += f"{indent}    raise ValueError('missing git_commit')\n"

open(path, "w").write(src[:insert_pos] + marker + src[insert_pos:])
print("PATCHED")
PY

python3 -m py_compile "$FILE" || { echo "!! syntax error"; exit 1; }
echo "==> syntax ok"
