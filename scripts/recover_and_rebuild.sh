#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

RELEASE_DIR="data/v6-publications/releases/62aee44631efbd911cb818e43c319b0b7e00c41f2cf0c57c1a924bcf45c90695"
BAK="$RELEASE_DIR/release_gate_v2_extended.json.bak.1798402989"

echo "=== 1. Restore gate file from .bak ==="
if [ -f "$BAK" ]; then
  cp "$BAK" "$RELEASE_DIR/release_gate_v2_extended.json"
  rm -f "$BAK"
  echo "    restored, removed .bak"
else
  echo "    !! backup missing, listing dir:"
  ls -la "$RELEASE_DIR"
fi

echo
echo "=== 2. Confirm gate hash is back to 2fbe6c34... ==="
python3 - <<PY
import json
from pathlib import Path
g = json.loads(Path("$RELEASE_DIR/release_gate_v2_extended.json").read_text())
print("gate:", g.get("metadata_hash"))
PY

echo
echo "=== 3. Confirm original 3-failure state (semantic mismatch, not manifest) ==="
python3 -m unittest -v \
  intelligence_v6.tests.test_consumer_gateway.ConsumerGatewayTests.test_active_release \
  2>&1 | grep -E "ValueError|FAIL|ERROR|OK" | head -3

echo
echo "=== 4. Backup data/*.json before rebuild ==="
mkdir -p /tmp/v6-rebuild-backup
cp data/*.json /tmp/v6-rebuild-backup/ 2>/dev/null
echo "    backed up to /tmp/v6-rebuild-backup"

echo
echo "=== 5. Attempt rebuild: generate_candidate + publish ==="
python3 - <<'PY'
import inspect, sys
from intelligence_v6.publication import integrated, transaction

print("signature: generate_candidate" + str(inspect.signature(integrated.generate_candidate)))
print()

try:
    candidate = integrated.generate_candidate()
    print(f"created: {candidate}")
except TypeError as e:
    print(f"!! needs args: {e}")
    print()
    print("source:")
    print(inspect.getsource(integrated.generate_candidate))
    sys.exit(1)
except Exception as e:
    print(f"!! error: {type(e).__name__}: {e}")
    print()
    print("source:")
    print(inspect.getsource(integrated.generate_candidate))
    sys.exit(1)

try:
    release = transaction.publish(candidate, "data/v6-publications")
    print(f"published: {release}")
except Exception as e:
    print(f"!! publish failed: {type(e).__name__}: {e}")
    sys.exit(1)
PY

echo
echo "=== 6. Run the 3 failing tests ==="
python3 -m unittest -v \
  intelligence_v6.tests.test_consumer_gateway.ConsumerGatewayTests.test_active_release \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_dashboard_verified_default \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_source_state_verified_default \
  2>&1 | tail -10

echo
echo "=== 7. Full suite ==="
python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | tail -3

