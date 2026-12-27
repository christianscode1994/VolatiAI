#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== 0. Preconditions ==="
for f in data/metadata.json data/source_health_report.json data/release_gate_v2_extended.json; do
  if [ -f "$f" ]; then
    echo "  OK $f ($(wc -c < "$f") bytes)"
  else
    echo "  MISSING: $f"
  fi
done

echo
echo "=== 1. Current state: fresh hash vs active release gate ==="
python3 - <<'PY'
import json
from pathlib import Path

fresh = json.loads(Path("data/release_gate_v2_extended.json").read_text())["metadata_hash"]
print(f"fresh gate hash:   {fresh}")

active = json.loads(Path("data/v6-publications/active.json").read_text())
print(f"active pointer:    {active}")

rid = active.get("release_id") if isinstance(active, dict) else str(active)
rdir = Path("data/v6-publications/releases") / rid
if rdir.is_dir():
    g = json.loads((rdir / "release_gate_v2_extended.json").read_text())
    print(f"release gate hash: {g['metadata_hash']}")
    print(f"match:             {g['metadata_hash'] == fresh}")
else:
    print(f"  (release dir not found: {rdir})")
PY

echo
echo "=== 2. Publish: candidate=data/, destination=data/v6-publications ==="
python3 - <<'PY'
from intelligence_v6.publication.transaction import publish
try:
    rid = publish("data", "data/v6-publications")
    print(f"SUCCESS: new release_id = {rid}")
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()
PY

echo
echo "=== 3. Post-publish active pointer ==="
cat data/v6-publications/active.json 2>/dev/null
echo
ls -la data/v6-publications/releases/ 2>/dev/null

echo
echo "=== 4. Run 3 previously-failing tests ==="
python3 -m unittest -v \
  intelligence_v6.tests.test_consumer_gateway.ConsumerGatewayTests.test_active_release \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_dashboard_verified_default \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_source_state_verified_default \
  2>&1 | tail -10

echo
echo "=== 5. Full suite ==="
python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | tail -3
