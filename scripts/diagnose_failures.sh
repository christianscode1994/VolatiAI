#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== FAILING TEST NAMES ==="
python3 -m unittest discover -s intelligence_v6/tests -t . -v 2>&1 \
  | grep -E '^(FAIL|ERROR):' | sort -u

echo
echo "=== FIRST FAILURE TRACEBACK (30 lines) ==="
python3 -m unittest discover -s intelligence_v6/tests -t . -v 2>&1 \
  | awk '/^FAIL:/{flag=1} flag{print} /^={20}/{if(flag) exit}' | head -40

echo
echo "=== FIRST ERROR TRACEBACK (30 lines) ==="
python3 -m unittest discover -s intelligence_v6/tests -t . -v 2>&1 \
  | awk '/^ERROR:/{flag=1} flag{print} /^={20}/{if(flag) exit}' | head -40

echo
echo "=== signals package shape ==="
ls -la intelligence_v6/signals* 2>/dev/null || echo "  (no signals*)"
[ -f intelligence_v6/signals.py ] && echo "  ⚠ signals.py EXISTS — module/package conflict" || echo "  no signals.py"
[ -f intelligence_v6/signals/__init__.py ] && echo "  signals/__init__.py present" || echo "  ⚠ signals/__init__.py MISSING"

echo
echo "=== last 8 commits (what changed since last green run) ==="
git log --oneline -8

echo
echo "=== diff stat 9e4aa4d4..HEAD (changes since fatal became 0) ==="
git diff --stat 9e4aa4d4..HEAD 2>/dev/null | tail -20
