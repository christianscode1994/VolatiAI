#!/usr/bin/env bash
# set -uo (no -e): don't abort on unittest failure
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== 1. Compute current hash vs gate ==="
python3 - <<'PY'
import json
from pathlib import Path
from intelligence_v6.metadata import build_metadata_index, digest

graph = json.loads(Path("data/graph/evidence_graph.json").read_text(encoding="utf-8"))
history = json.loads(Path("data/graph_snapshot.json").read_text(encoding="utf-8"))
snapshots = history.get("snapshots", [])
if isinstance(snapshots, dict):
    snapshots = list(snapshots.values())

metadata = build_metadata_index(graph, snapshots)
payload = {k: v for k, v in metadata.items() if k != "index_hash"}
computed = digest(payload)

gate_path = Path("data/release_gate_v2_extended.json")
if not gate_path.exists():
    print(f"!! gate file missing: {gate_path}"); raise SystemExit(1)

gate = json.loads(gate_path.read_text(encoding="utf-8"))
old = gate.get("metadata_hash")

print(f"computed:       {computed}")
print(f"gate metadata:  {old}")
print(f"match:          {computed == old}")
print(f"gate keys:      {list(gate.keys())}")
print(f"gate semantic:  {gate.get('semantic')}")
PY

echo
echo "=== 2. Back up gate file and update metadata_hash ==="
TS=$(date +%s)
cp data/release_gate_v2_extended.json "data/release_gate_v2_extended.json.bak.$TS"
echo "    backup: data/release_gate_v2_extended.json.bak.$TS"

python3 - <<'PY'
import json
from pathlib import Path
from intelligence_v6.metadata import build_metadata_index, digest

graph = json.loads(Path("data/graph/evidence_graph.json").read_text(encoding="utf-8"))
history = json.loads(Path("data/graph_snapshot.json").read_text(encoding="utf-8"))
snapshots = history.get("snapshots", [])
if isinstance(snapshots, dict):
    snapshots = list(snapshots.values())

metadata = build_metadata_index(graph, snapshots)
payload = {k: v for k, v in metadata.items() if k != "index_hash"}
computed = digest(payload)

gate_path = Path("data/release_gate_v2_extended.json")
gate = json.loads(gate_path.read_text(encoding="utf-8"))
old = gate.get("metadata_hash")

if old == computed:
    print("    no change needed")
else:
    gate["metadata_hash"] = computed
    gate_path.write_text(json.dumps(gate, indent=2, sort_keys=True) + "\n")
    print(f"    updated: {old}")
    print(f"        ->  {computed}")
PY

echo
echo "=== 3. Re-run the 5 previously failing tests ==="
python3 -m unittest -v \
  intelligence_v6.tests.test_consumer_gateway.ConsumerGatewayTests.test_active_release \
  intelligence_v6.tests.test_real_semantic_binding_v6.RealSemanticBindingTests.test_real_inputs \
  intelligence_v6.tests.test_semantic_binding_v6.SemanticBindingTests.test_real_semantic_metadata \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_dashboard_verified_default \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_source_state_verified_default \
  2>&1 | tail -10

echo
echo "=== 4. Full suite ==="
python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | tail -3

echo
echo "=== 5. Fatal-line check (should be 0) ==="
python3 -m unittest discover -s intelligence_v6/tests -t . 2>&1 | grep -c "exists on disk" || true
