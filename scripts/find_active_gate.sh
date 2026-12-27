#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== 1. Full gateway.py (resolve_release + load + defaults) ==="
nl -ba intelligence_v6/consumers/gateway.py

echo
echo "=== 2. Every release_gate_v2_extended.json in the tree ==="
find . -name 'release_gate_v2_extended.json' 2>/dev/null \
  | grep -v '.bak' \
  | grep -v node_modules \
  | while IFS= read -r f; do
      h=$(python3 -c "import json; print(json.load(open('$f')).get('metadata_hash','?'))" 2>/dev/null)
      echo "  $f  ->  $h"
  done

echo
echo "=== 3. Candidate active-release directories ==="
for d in data/publication/active data/releases/active data/active data/current data/publication/current data/release data/publication; do
  if [ -d "$d" ]; then
    echo "  exists: $d"
    ls -la "$d" 2>/dev/null | head -10
  fi
done

echo
echo "=== 4. Run the failing call directly, catch and show the gate it read ==="
python3 - <<'PY'
import inspect, json, traceback
from intelligence_v6.consumers import gateway

print("load signature:          ", inspect.signature(gateway.load))
print("resolve_release signature:", inspect.signature(gateway.resolve_release))
print()

# Show the default destination (whatever load defaults to)
src = inspect.getsource(gateway.load)
for line in src.splitlines():
    if "destination" in line or "resolve_release" in line:
        print("  ", line)

print()
print("--- Calling load('health') and catching the failure ---")
try:
    gateway.load("health")
except Exception as e:
    print(f"{type(e).__name__}: {e}")
    traceback.print_exc()

print()
print("--- What does resolve_release read? Call it with default dest ---")
try:
    # Try a call with no args (may fail if arg is required)
    r = gateway.resolve_release()
    print("resolved:", r)
except TypeError as e:
    print("TypeError (arg required):", e)
PY

echo
echo "=== 5. Where does source_state/cli.py and dashboard.py get their destination? ==="
nl -ba intelligence_v6/cli/dashboard.py | head -40
echo "---"
nl -ba intelligence_v6/source_state/cli.py | head -40

echo
echo "=== 6. Any code defining 'active' / DEFAULT_DESTINATION / ACTIVE_RELEASE ==="
grep -rnE 'DEFAULT_DESTINATION|DEFAULT_RELEASE|ACTIVE_RELEASE|active_release|resolve_release' \
  intelligence_v6/ 2>/dev/null | grep -v '.bak' | head -30
