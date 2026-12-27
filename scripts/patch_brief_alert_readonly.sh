#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

for f in volatiai_brief.py volatiai_alert.py; do
  [ -f "$f" ] || { echo "!! $f not found"; continue; }
  if grep -q 'readonly=1' "$f"; then
    echo "==> $f already patched"; continue
  fi

  cp "$f" "$f.bak.$(date +%s)"
  python3 - "$f" <<'PY'
import re, sys
path = sys.argv[1]
src = open(path).read()

# Match .../signal" or .../signal' with no query already attached
pat = re.compile(r'(?P<prefix>["\'])(?P<url>[^"\']*?/signal)(?P=suffix|["\'])')
# simpler: match the literal /signal closing quote
pat = re.compile(r'(["\'])([^"\']*?/signal)\1')

def repl(m):
    q, url = m.group(1), m.group(2)
    if '?' in url:
        return f'{q}{url}&readonly=1{q}'
    return f'{q}{url}?readonly=1{q}'

new, n = pat.subn(repl, src)
if n == 0:
    print(f"!! no /signal literal found in {path}", file=sys.stderr); sys.exit(1)
open(path, 'w').write(new)
print(f"patched {path}: {n} call(s)")
PY

  python3 -m py_compile "$f" || { echo "!! syntax error"; exit 1; }
  echo "    syntax ok"
done
