#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== 1. What did 38147f6e change in data/v6-publications? ==="
git show --stat 38147f6e -- data/v6-publications/ || true

echo
echo "=== 2. Restore data/v6-publications to pre-38147f6e state ==="
git checkout 38147f6e~1 -- data/v6-publications/
echo "    restored"

echo
echo "=== 3. Any leftover .bak files? ==="
find data/v6-publications -name '*.bak.*' -type f 2>/dev/null | while IFS= read -r f; do
  echo "  found: $f"
done

echo
echo "=== 4. Verify gate hashes now ==="
python3 - <<'PY'
import json
from pathlib import Path
for f in Path("data/v6-publications").rglob("release_gate_v2_extended.json"):
    g = json.loads(f.read_text())
    print(f"  {f}: {g.get('metadata_hash', '?')[:16]}...")
PY

echo
echo "=== 5. Check the release manifest validates again ==="
python3 - <<'PY'
import json
from pathlib import Path
for f in Path("data/v6-publications").rglob("manifest.json"):
    try:
        m = json.loads(f.read_text())
        print(f"  {f}: {len(m.get('files', m))} entries")
    except Exception as e:
        print(f"  {f}: {e}")
PY

echo
echo "=== 6. Run the 3 previously failing tests ==="
python3 -m unittest -v \
  intelligence_v6.tests.test_consumer_gateway.ConsumerGatewayTests.test_active_release \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_dashboard_verified_default \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_source_state_verified_default \
  2>&1 | tail -20

echo
echo "=== 7. Full suite status ==="
python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | tail -3

echo
echo "=== 8. Working tree status in data/ ==="
git status --short data/
