#!/usr/bin/env bash
# scripts/fix_null_sha_warning.sh
# Diagnose the "exists on disk, but not in 0000...000" git fatal.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"
REPO_ROOT="$(pwd)"
TARGET="data/metadata.json"
NULL_SHA="0000000000000000000000000000000000000000"

echo "==> Repo: $REPO_ROOT"

echo
echo "==> Step 1: capture the exact git call that produces the fatal"
TRACE=/tmp/v6.trace.log
: >"$TRACE"
if [ -f scripts/verify_intelligence_v6.sh ]; then
  GIT_TRACE=1 bash scripts/verify_intelligence_v6.sh >"$TRACE" 2>&1 || true
  fatal_line=$(grep -n "exists on disk, but not in" "$TRACE" | head -1 | cut -d: -f1 || true)
  if [ -n "${fatal_line:-}" ]; then
    echo "    fatal at trace line $fatal_line"
    echo "    --- context ---"
    start=$((fatal_line - 12)); [ "$start" -lt 1 ] && start=1
    sed -n "${start},${fatal_line}p" "$TRACE"
    echo "    --- git calls before fatal ---"
    sed -n "1,${fatal_line}p" "$TRACE" | grep -E "trace: (built-in|exec|run_command): git" | tail -15 || true
  else
    echo "    did not reproduce in verify script (may fire only inside tests)"
  fi
else
  echo "    scripts/verify_intelligence_v6.sh not found"
fi

echo
echo "==> Step 2: explicit null-SHA references in sources"
grep -rn "$NULL_SHA" "$REPO_ROOT" \
  --include='*.sh' --include='*.py' --include='*.js' --include='*.mjs' --include='*.cjs' \
  --include='*.yaml' --include='*.yml' \
  --exclude-dir=.git --exclude-dir=node_modules --exclude-dir=.venv --exclude-dir=dist \
  2>/dev/null || echo "    (none)"

echo
echo "==> Step 3: git diff-index / diff-tree against HEAD in scripts/hooks/CI"
grep -rnE 'git[[:space:]]+(diff-index|diff-tree)[^|]*HEAD' \
  "$REPO_ROOT"/scripts "$REPO_ROOT"/.githooks "$REPO_ROOT"/.github 2>/dev/null || echo "    (none)"

echo
echo "==> Step 4: Python tests shelling out to git"
grep -rnE 'subprocess.*git|git.*diff-index|git.*diff-tree' \
  "$REPO_ROOT"/intelligence_v6 "$REPO_ROOT"/tests 2>/dev/null || echo "    (none)"

echo
echo "==> Step 5: how to fix the line found in Step 1"
cat <<'TXT'
The fatal 'exists on disk, but not in 0000...' is emitted by git diff-index /
git diff when the tree-ish passed does not contain the path AND the path is in
the worktree. 40 zeros = "empty tree" placeholder, usually chosen because HEAD
was unborn (no commits) in that context.

Replacements:

  A) compare against the index, not HEAD:
       git diff --cached -- data/metadata.json

  B) real empty tree:
       EMPTY_TREE=$(git hash-object -t tree /dev/null)
       git cat-file -e "$EMPTY_TREE:data/metadata.json" 2>/dev/null || echo absent

  C) is it tracked in index?
       git ls-files --error-unmatch -- data/metadata.json >/dev/null 2>&1

  D) does it exist in worktree?
       [ -e data/metadata.json ]

  E) guard: is HEAD born?
       git rev-parse --verify HEAD >/dev/null 2>&1 || echo "unborn HEAD"
TXT

echo
echo "==> Step 6: is data/metadata.json ignored?"
git check-ignore -v "$TARGET" || echo "    not ignored"
