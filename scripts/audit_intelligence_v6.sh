#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 -m intelligence_v6.integration.monitor "$@"
