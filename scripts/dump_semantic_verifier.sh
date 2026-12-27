#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== 1. consumers/semantic.py (numbered) ==="
nl -ba intelligence_v6/consumers/semantic.py

echo
echo "=== 2. gate file structure (all nested fields) ==="
python3 - <<'PY'
import json
from pathlib import Path
g = json.loads(Path("data/release_gate_v2_extended.json").read_text())

def show(d, prefix=""):
    if isinstance(d, dict):
        for k, v in sorted(d.items()):
            if isinstance(v, (dict, list)):
                if isinstance(v, dict):
                    print(f"{prefix}{k}:")
                    show(v, prefix + "  ")
                else:
                    print(f"{prefix}{k}: [{len(v)} item(s)]")
                    if v and isinstance(v[0], dict):
                        print(f"{prefix}  first: {v[0]}")
            else:
                s = repr(v)
                print(f"{prefix}{k}: {s[:120]}")
show(g)
PY

echo
echo "=== 3. anywhere the gate writes metadata_hash (or other hash fields) ==="
grep -rn 'release_gate_v2_extended\|metadata_hash\|independent' \
  --include='*.py' intelligence_v6/ scripts/ 2>/dev/null \
  | grep -v '.bak' | head -30

echo
echo "=== 4. sanity: standard hash vs gate ==="
python3 - <<'PY'
import json
from pathlib import Path
from intelligence_v6.metadata import build_metadata_index, digest

graph = json.loads(Path("data/graph/evidence_graph.json").read_text(encoding="utf-8"))
history = json.loads(Path("data/graph_snapshot.json").read_text(encoding="utf-8"))
snaps = history.get("snapshots", [])
if isinstance(snaps, dict):
    snaps = list(snaps.values())

meta = build_metadata_index(graph, snaps)
payload = {k: v for k, v in meta.items() if k != "index_hash"}
std = digest(payload)
gate = json.loads(Path("data/release_gate_v2_extended.json").read_text(encoding="utf-8"))
print(f"standard:  {std}")
print(f"gate:      {gate.get('metadata_hash')}")
print(f"match:     {std == gate.get('metadata_hash')}")
print(f"payload keys: {sorted(payload.keys())}")
PY

echo
echo "=== 5. test_consumer_gateway to see what it expects ==="
nl -ba intelligence_v6/tests/test_consumer_gateway.py | head -30

echo
echo "=== 6. test_consumer_migration (the two FAIL tests) ==="
nl -ba intelligence_v6/tests/test_consumer_migration.py | head -50
