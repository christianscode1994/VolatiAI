#!/usr/bin/env bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT"

echo "=== 1. Check what changed in source manifest / semantic gate ==="
git status --short
python3 - <<'PY'
import json, pathlib
p = sorted(pathlib.Path(".volatiai-acceptance/v111").glob("*.json"), key=lambda x: x.stat().st_mtime)[-1]
d = json.loads(p.read_text())
print("Latest v111 artifact:", p)
print("evidence:", json.dumps(d.get("evidence", {}), indent=2)[:2000])
PY

echo "=== 2. Re-align worker build-info & deploy via ./deploy.sh ==="
if [ -x "./deploy.sh" ]; then
  ./deploy.sh
elif [ -f "./deploy.sh" ]; then
  bash ./deploy.sh
else
  python3 scripts/generate-build-info.py
  (cd workers/sector-slow && npx wrangler deploy)
fi

echo "=== 3. Re-run G08 & v111 DAG ==="
python3 scripts/g08_evidence_v114.py || true
LATEST_G08="$(ls -t .volatiai-acceptance/g08-v114/*.json 2>/dev/null | head -n 1 | xargs -r basename | sed 's/\.json$//' || true)"
if [ -n "$LATEST_G08" ]; then
  VOLATIAI_EXPECTED_G08_EVIDENCE_DIGEST="$LATEST_G08" python3 scripts/v111_evidence_dag.py || true
fi

echo "=== 4. Check remaining hard blockers ==="
[ -z "${CLOUDFLARE_API_TOKEN:-}" ] && echo "MISSING: CLOUDFLARE_API_TOKEN (needed for deployment_metadata)" || echo "OK: CLOUDFLARE_API_TOKEN set"
