#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== verify_release_baseline (security.py, numbered) ==="
line=$(grep -nE '^def verify_release_baseline\b' intelligence_v6/publication/security.py \
  | head -1 | cut -d: -f1)
end=$(awk -v s="$line" 'NR>s && /^(def |class )/{print NR-1; exit} END{print NR}' \
  intelligence_v6/publication/security.py)
sed -n "${line},${end}p" intelligence_v6/publication/security.py \
  | nl -ba -w4 -s': '
echo "    (lines ${line}..${end})"

echo
echo "=== git / subprocess / commit lines in security.py ==="
grep -nE 'subprocess|git[^a-z]|metadata\.json|:data/metadata|commit' \
  intelligence_v6/publication/security.py || true

echo
echo "=== fixture in test_publication_security.py (lines 30..90) ==="
sed -n '30,90p' intelligence_v6/tests/test_publication_security.py | nl -ba -v30

echo
echo "=== callers ==="
grep -nE 'verify_release_baseline' \
  intelligence_v6/publication/transaction.py \
  intelligence_v6/consumers/gateway.py || true
