#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== 1. Run the 5 failing tests individually (full tracebacks) ==="
python3 -m unittest -v \
  intelligence_v6.tests.test_consumer_gateway.ConsumerGatewayTests.test_active_release \
  intelligence_v6.tests.test_real_semantic_binding_v6.RealSemanticBindingTests.test_real_inputs \
  intelligence_v6.tests.test_semantic_binding_v6.SemanticBindingTests.test_real_semantic_metadata \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_dashboard_verified_default \
  intelligence_v6.tests.test_consumer_migration.ConsumerMigrationTests.test_source_state_verified_default \
  2>&1

echo
echo "=== 2. Files the semantic binding tests reference ==="
for f in data/release_gate_v2_extended.json data/graph/evidence_graph.json data/graph_snapshot.json; do
  if [ -f "$f" ]; then
    echo "  present: $f ($(wc -c < "$f") bytes)"
  else
    echo "  ⚠ MISSING: $f"
  fi
done

echo
echo "=== 3. Does the gate's metadata_hash match the reconstructed index? ==="
python3 - <<'PY'
import json
from pathlib import Path

try:
    from intelligence_v6.metadata import build_metadata_index, digest
    from intelligence_v6.schema import validate_semantic_graph
except Exception as e:
    print(f"  import failed: {e}"); raise SystemExit

graph = json.loads(Path("data/graph/evidence_graph.json").read_text(encoding="utf-8"))
history = json.loads(Path("data/graph_snapshot.json").read_text(encoding="utf-8"))
snapshots = history.get("snapshots", [])
if isinstance(snapshots, dict):
    snapshots = list(snapshots.values())

validation = validate_semantic_graph(graph)
print(f"  graph valid: {validation['valid']}")
metadata = build_metadata_index(graph, snapshots)
payload = {k: v for k, v in metadata.items() if k != "index_hash"}
computed = digest(payload)
print(f"  computed index_hash:     {computed}")
print(f"  metadata['index_hash']:  {metadata['index_hash']}")
print(f"  match:                   {computed == metadata['index_hash']}")

gate_path = Path("data/release_gate_v2_extended.json")
if gate_path.exists():
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    print(f"  gate.metadata_hash:      {gate.get('metadata_hash')}")
    print(f"  gate.status:             {gate.get('semantic',{}).get('status')}")
    print(f"  gate matches computed:   {gate.get('metadata_hash') == computed}")
else:
    print("  gate file MISSING — that alone will make test_real_inputs fail")
PY

echo
echo "=== 4. Where is `verified_default` referenced in consumer_migration? ==="
grep -nE 'verified|default' intelligence_v6/tests/test_consumer_migration.py 2>/dev/null | head -20 || true

echo
echo "=== 5. git log since the 121-OK checkpoint ==="
git log --oneline -12
