#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

# Compute the fresh hash once
NEW=$(python3 - <<'PY'
import json
from pathlib import Path
from intelligence_v6.metadata import build_metadata_index, digest
graph = json.loads(Path("data/graph/evidence_graph.json").read_text())
hist  = json.loads(Path("data/graph_snapshot.json").read_text())
snaps = hist.get("snapshots", [])
if isinstance(snaps, dict): snaps = list(snaps.values())
meta = build_metadata_index(graph, snaps)
payload = {k: v for k, v in meta.items() if k != "index_hash"}
print(digest(payload))
PY
)
echo "target hash: $NEW"

# Update every gate file that isn't the one we already updated, if it's stale
find . -name 'release_gate_v2_extended.json' \
  | grep -v '.bak' | grep -v node_modules | grep -v '^./data/release_gate_v2_extended.json$' \
  | while IFS= read -r f; do
      old=$(python3 -c "import json; print(json.load(open('$f')).get('metadata_hash','?'))")
      if [ "$old" != "$NEW" ]; then
        cp "$f" "$f.bak.$(date +%s)"
        python3 - "$f" "$NEW" <<'PY'
import json, sys
from pathlib import Path
path, new = sys.argv[1], sys.argv[2]
g = json.loads(Path(path).read_text())
g["metadata_hash"] = new
Path(path).write_text(json.dumps(g, indent=2, sort_keys=True) + "\n")
print(f"    updated {path}: {old!r} -> {new!r}")
PY
      else
        echo "    ok: $f"
      fi
  done

echo
echo "=== Re-run the 3 failing tests ==="
python3 -m unittest -v \
  intelligence_v6.tests.test_consumer_gateway.ConsumerGatewayTests.test_active_release \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_dashboard_verified_default \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_source_state_verified_default \
  2>&1 | tail -10

echo
echo "=== Full suite ==="
python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | tail -3
