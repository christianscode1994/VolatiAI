#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 -m intelligence_v6.consumers.cli metadata >/dev/null
python3 -m intelligence_v6.consumers.cli health >/dev/null
python3 -m intelligence_v6.consumers.cli gate >/dev/null

echo "Verified active V6 release: PASS"
