#!/usr/bin/env bash
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

echo "=== VOLATIAI RELEASE GATE ==="

echo "[1] Git diff"
git diff --check

echo "[2] JavaScript syntax"
node --check workers/sector-slow/src/index.js
node --check workers/sector-dense/src/index.js

echo "[3] Policy syntax"
node --check scripts/volatiai_hardening_policy.mjs

echo "[4] Policy tests"
node --test tests/hardening_policy.test.mjs

echo "[5] Python syntax"
python3 - <<'PY'
import ast
from pathlib import Path

for root in ("intelligence_v6",):
    for path in Path(root).rglob("*.py"):
        if "backups" in path.parts:
            continue
        ast.parse(path.read_text(), filename=str(path))

print("Python syntax PASS")
PY

echo "[6] Workflow authentication references"

grep -q 'secrets.RUN_TOKEN' \
  .github/workflows/corr-snapshot.yml

grep -q 'secrets.RUN_TOKEN' \
  .github/workflows/publish.yml

echo "[7] Existing security tests"

python3 -m unittest discover \
  -s intelligence_v6/tests \
  -p 'test_publication_security.py' \
  -v

echo "========================================"
echo " RELEASE GATE PASSED"
echo "========================================"
