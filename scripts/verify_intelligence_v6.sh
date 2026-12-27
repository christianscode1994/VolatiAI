#!/usr/bin/env bash
set -euo pipefail

if [ -n "${BASH_SOURCE[0]:-}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
else
  REPO_ROOT="$(pwd)"
fi

cd "${REPO_ROOT}"

echo "=== VERIFIED ACTIVE RELEASE ==="
bash scripts/verify_v6_active.sh

echo "=== VERIFY INTELLIGENCE V6 ==="
python3 -m compileall -q intelligence_v6
python3 -m unittest discover -s intelligence_v6/tests -t .

python3 - <<'PY'
import json
from pathlib import Path

from intelligence_v6.source_metadata.publisher import verify_metadata_integrity

ok, errors = verify_metadata_integrity(
    "data/metadata.json",
    "data/source_health_report.json",
)
if not ok or errors:
    raise SystemExit(f"metadata integrity failed: {errors}")

report = json.loads(Path("data/source_health_report.json").read_text(encoding="utf-8"))
if report.get("source_count") != 211:
    raise SystemExit(f"unexpected source_count: {report.get('source_count')}")

gate = json.loads(Path("data/release_gate_v2_extended.json").read_text(encoding="utf-8"))
if gate.get("semantic", {}).get("status") != "PASS":
    raise SystemExit(f"semantic gate not PASS: {gate.get('semantic')}")

print("verify_intelligence_v6: OK")
PY


echo "=== CROSS-ARTIFACT AUDIT ==="
python3 -m intelligence_v6.integration.monitor


echo "=== INDEPENDENT SEMANTIC HASH ==="
python3 - <<'SEMANTIC_EOF'
from intelligence_v6.verification.semantic_binding import (
    verify_semantic_binding,
)

result = verify_semantic_binding()

if not result["verified"]:
    raise SystemExit("Semantic verification failed")

print("Semantic hash:", result["index_hash"])
SEMANTIC_EOF
