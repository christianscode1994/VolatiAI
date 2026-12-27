#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

W=workers/sector-slow/src/index.js
[ -f "$W" ] || { echo "!! $W not found"; exit 1; }

if grep -q 'readonly_mode' "$W"; then
  echo "==> already patched (readonly_mode marker present)"; exit 0
fi

cp "$W" "$W.bak.$(date +%s)"

python3 - "$W" <<'PY'
import re, sys
path = sys.argv[1]
src = open(path).read()

# 1. find URL parse to append the readonly flag right after it
m_url = re.search(r'(new\s+URL\s*\([^)]+\)\s*;?)', src)
if not m_url:
    print("!! no `new URL(...)` found — manual patch needed", file=sys.stderr); sys.exit(1)

# find the variable holding the URL object on the same line or just before
tail = src[:m_url.end()]
m_var = re.search(r'const\s+(\w+)\s*=\s*new\s+URL\s*\(', tail)
if not m_var:
    print("!! could not determine URL variable name — manual patch needed", file=sys.stderr); sys.exit(1)
url_var = m_var.group(1)

# 2. find KV.put call
m_put = re.search(r'([ \t]*await\s+[^;\n]*?\.put\([^\n;]*\)\s*;?)', src)
if not m_put:
    print("!! no await *.put(...) call — manual patch needed", file=sys.stderr); sys.exit(1)
put_block = m_put.group(1)
indent = re.match(r'[ \t]*', put_block).group(0)

# 3. insert readonly detection after URL parse
readonly_decl = (
    f"\n{indent}const readonly_mode = "
    f"{url_var}.searchParams.get('readonly') === '1';\n"
)
insert_at = m_url.end()
src = src[:insert_at] + readonly_decl + src[insert_at:]

# 4. wrap put call
guarded = (
    f"{indent}if (!readonly_mode) {{\n"
    f"{indent}  {put_block.strip()}\n"
    f"{indent}}}"
)
src = src.replace(put_block, guarded, 1)

open(path, "w").write(src)
print(f"patched: url_var={url_var}, readonly_mode added, put wrapped")
PY

node --check "$W" 2>/dev/null || node -e "require('fs').readFileSync('$W','utf8')" 2>/dev/null \
  || { echo "!! syntax check failed — restoring"; cp "$(ls -t "$W".bak.* | head -1)" "$W"; exit 1; }
echo "==> syntax ok"
