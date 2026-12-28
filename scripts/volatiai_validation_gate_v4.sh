#!/usr/bin/env bash
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

: "${VOLATIAI_CANDIDATE:?Candidate directory required}"

echo "=== VOLATIAI VALIDATION GATE V4 ==="

echo "[1] Candidate syntax"
node --check "$VOLATIAI_CANDIDATE/workers/sector-slow/src/index.js"
node --check "$VOLATIAI_CANDIDATE/workers/sector-dense/src/index.js"

echo "[2] Runtime security"
node --test tests/worker_security_v4.test.mjs

echo "[3] Existing policy tests"
node --test tests/hardening_policy.test.mjs

echo "[4] Git diff"
git diff --check

echo "[5] Workflow authentication"
grep -q 'secrets.RUN_TOKEN' .github/workflows/corr-snapshot.yml
grep -q 'secrets.RUN_TOKEN' .github/workflows/publish.yml
grep -q 'secrets.RUN_TOKEN' .github/workflows/sectors.yml

echo "[6] Publication security"
python3 -m unittest discover \
  -s intelligence_v6/tests \
  -p 'test_publication_security.py' \
  -v

echo "[7] MCP isolation"
git diff --quiet -- workers/volatiai-mcp

echo "=== VALIDATION GATE PASSED ==="
