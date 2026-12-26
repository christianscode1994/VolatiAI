#!/usr/bin/env bash
set -euo pipefail

if [ -n "${BASH_SOURCE[0]:-}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
elif [ -f "$0" ]; then
  SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
else
  echo "ERROR: cannot determine script location." >&2; exit 2
fi

ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"
if [ ! -d ".git" ]; then echo "ERROR: $ROOT not a repo root." >&2; exit 2; fi

echo "=== VOLATIAI INTELLIGENCE V6 — FULL RUN ==="
echo "repo: $ROOT"
echo

echo "=== 1. SECRET SCAN ==="
if [ -f scripts/check_secrets.py ]; then
  python3 "$ROOT/scripts/check_secrets.py"
else
  echo "WARN: scripts/check_secrets.py missing — skipping"
fi

echo; echo "=== 2. COMPILE ==="
python3 -m compileall -q intelligence_v6

echo; echo "=== 3. REGRESSION TESTS ==="
python3 -m unittest discover -s intelligence_v6/tests -t . -v

echo; echo "=== 4. SOURCE-STATE ANALYSIS ==="
python3 -m intelligence_v6.source_state.cli

echo; echo "=== 5. METADATA PUBLICATION ==="
if [ -f "data/graph_snapshot.json" ]; then
  if [ -n "${VOLATIAI_NOW:-}" ]; then
    python3 -m intelligence_v6.source_metadata.publisher \
      --snapshots data/graph_snapshot.json --out data --now "$VOLATIAI_NOW"
  else
    python3 -m intelligence_v6.source_metadata.publisher \
      --snapshots data/graph_snapshot.json --out data
  fi
elif [ -d "docs/snapshots" ]; then
  python3 -m intelligence_v6.source_metadata.publisher \
    --snapshots docs/snapshots --out data
else
  echo "WARN: no snapshot source found — skipping metadata publication." >&2
fi

echo; echo "=== 6. OPERATIONAL DASHBOARD ==="
if [ -f "data/source_health_report.json" ]; then
  python3 -m intelligence_v6.cli.dashboard --report data/source_health_report.json
else
  echo "WARN: source_health_report.json missing — skipping"
fi

echo; echo "=== 7. METADATA INTEGRITY ==="
python3 - << 'INT_EOF' || true
from intelligence_v6.source_metadata import verify_metadata_integrity
import json, sys
ok, errs = verify_metadata_integrity("data/metadata.json", "data/source_health_report.json")
print(json.dumps({"integrity_ok": ok, "errors": errs}, indent=2, sort_keys=True))
sys.exit(0 if ok else 1)
INT_EOF

echo; echo "=== 8. SEMANTIC GATE (extended, requires source metadata) ==="
python3 -m intelligence_v6.release_gate_v2_extended \
  --require-source-metadata \
  --metadata data/metadata.json \
  --report data/source_health_report.json \
  --out data/release_gate_v2_extended.json

echo; echo "=== 9. VERIFIED GATE (expected INCOMPLETE) ==="
python3 -m intelligence_v6.release_gate || true

echo; echo "=== 10. GIT STATUS ==="
git status --short

echo; echo "=== DONE ==="
