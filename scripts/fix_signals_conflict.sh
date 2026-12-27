#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

if [ -f intelligence_v6/signals.py ]; then
  echo "==> signals.py exists — renaming package to signal_severity"
  git mv intelligence_v6/signals/severity.py intelligence_v6/signal_severity.py 2>/dev/null || \
    mv intelligence_v6/signals/severity.py intelligence_v6/signal_severity.py
  rmdir intelligence_v6/signals 2>/dev/null || true
  # update the import in the test
  sed -i.bak 's/intelligence_v6\.signals\.severity/intelligence_v6.signal_severity/' \
    intelligence_v6/tests/test_severity.py
elif [ ! -f intelligence_v6/signals/__init__.py ]; then
  echo "==> adding signals/__init__.py (namespace package hygiene)"
  touch intelligence_v6/signals/__init__.py
fi
python3 -m unittest intelligence_v6.tests.test_severity -v 2>&1 | tail -3
