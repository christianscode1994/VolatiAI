#!/usr/bin/env bash
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "=== 1. publication/cli.py interface ==="
python3 -m intelligence_v6.publication.cli --help 2>&1 | head -40

echo
echo "=== 2. publication/cli.py source ==="
nl -ba intelligence_v6/publication/cli.py 2>/dev/null | head -60

echo
echo "=== 3. integrated.py entry points ==="
grep -nE '^def |^if __name__|^    p\.|add_argument|argparse' \
  intelligence_v6/publication/integrated.py 2>/dev/null | head -40

echo
echo "=== 4. transaction.py publish signature ==="
grep -nE '^def publish|^def active_release' \
  intelligence_v6/publication/transaction.py 2>/dev/null

echo
echo "=== 5. What's inside the current active release? ==="
ls -la data/v6-publications/releases/62aee44631efbd911cb818e43c319b0b7e00c41f2cf0c57c1a924bcf45c90695/ 2>/dev/null | head -20

echo
echo "=== 6. Where's the 'active' pointer? ==="
ls -la data/v6-publications/ 2>/dev/null

echo
echo "=== 7. Who created the release dir? Check git log ==="
git log --oneline -3 -- 'data/v6-publications/releases/*/release_gate_v2_extended.json' 2>/dev/null
