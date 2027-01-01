#!/usr/bin/env bash
set -u
cd "$(git rev-parse --show-toplevel)"
PY="${PY:-python3}"

RT="$(find . -name 'runtime_evidence_v106.py' -not -path './.git/*' 2>/dev/null | head -1)"
echo "=== runtime script: $RT ==="

echo
echo "=== DAG config (lines 20-60) ==="
sed -n '20,60p' scripts/v111_evidence_dag.py

echo
echo "=== DAG runtime invocation (lines 360-450) ==="
sed -n '360,450p' scripts/v111_evidence_dag.py

echo
echo "=== Run runtime script twice, diff ==="
if [ -f "$RT" ]; then
  "$PY" "$RT" >/tmp/rt1.out 2>&1; echo "rc1=$?"
  "$PY" "$RT" >/tmp/rt2.out 2>&1; echo "rc2=$?"
  wc -c /tmp/rt1.out /tmp/rt2.out
  echo "--- diff ---"
  diff /tmp/rt1.out /tmp/rt2.out | head -80
fi

echo
echo "=== DAG imports ==="
head -25 scripts/v111_evidence_dag.py
grep -n "verify_signature\|import " scripts/v111_evidence_dag.py | head -20

echo
echo "=== verify_signature self-test ==="
"$PY" scripts/verify_signature.py --self-test 2>&1 | head -15
