#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "==> All 'git show' calls that reference metadata.json"
grep -rnE 'git[[:space:]]+show[^\n]*metadata\.json' \
  scripts .githooks .github intelligence_v6 intelligence_v5 2>/dev/null || echo "  (none)"

echo
echo "==> All places that build '<sha>:data/metadata.json' strings"
grep -rnE ':data/metadata\.json|metadata\.json' \
  scripts .githooks .github 2>/dev/null | grep -vE '^\s*#' | head -40 || true

echo
echo "==> All places that use a NULL/EMPTY sha variable (any name)"
grep -rnE '(^|[^A-Za-z0-9_])(NULL|EMPTY|ZERO|GENESIS)(_SHA|_HASH|_COMMIT)?[[:space:]]*=|0{40}' \
  scripts .githooks .github intelligence_v6 intelligence_v5 2>/dev/null \
  | grep -v 'llama.cpp' || true

echo
echo "==> Candidate list of SHAs the verify script iterates over"
grep -rnE 'snapshot.*sha|history.*sha|sha_list|commit.*list' \
  scripts intelligence_v6 2>/dev/null | head -20 || true
