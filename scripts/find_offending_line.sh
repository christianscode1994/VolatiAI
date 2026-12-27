#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

TRACE=/tmp/v6.xtrace.log
: >"$TRACE"

echo "==> Running verify under bash -x with PS4=file:line"
PS4='+ ${BASH_SOURCE##*/}:${LINENO}: ' bash -x scripts/verify_intelligence_v6.sh >"$TRACE" 2>&1 || true

echo
echo "==> Fatal context (15 lines before, 5 after)"
fatal_line=$(grep -n "exists on disk, but not in" "$TRACE" | head -1 | cut -d: -f1 || true)
if [ -n "${fatal_line:-}" ]; then
  start=$((fatal_line - 15)); [ "$start" -lt 1 ] && start=1
  end=$((fatal_line + 5))
  sed -n "${start},${end}p" "$TRACE"
else
  echo "  no fatal in this run (may only fire inside tests)"
fi

echo
echo "==> Every 'git show' traced, with file:line prefix"
grep -nE '^\+ [A-Za-z0-9_./-]+:[0-9]+:.*git show' "$TRACE" | head -30 || echo "  (none)"

echo
echo "==> Every 40-zero occurrence in the trace, with file:line"
grep -nE '^\+ [A-Za-z0-9_./-]+:[0-9]+:.*0{40}' "$TRACE" | head -30 || echo "  (none)"

echo
echo "==> Static: git show / :data/metadata.json call sites in scripts"
grep -rnE 'git[[:space:]]+show[^\n]*:data/metadata\.json' \
  scripts .githooks .github 2>/dev/null || echo "  (none)"

echo
echo "==> Static: loops that likely iterate SHAs"
grep -rnE 'for[[:space:]]+[A-Za-z_][A-Za-z0-9_]*[[:space:]]+in[[:space:]]+.*(rev-list|snapshot|history|commit|rev-parse)' \
  scripts .githooks .github 2>/dev/null | head -20 || echo "  (none)"
