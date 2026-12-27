#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

MODE="${1:-consume}"

case "$MODE" in
  consume)
    echo "=== V6 VERIFIED ACTIVE CONSUMPTION ==="

    bash scripts/verify_v6_active.sh

    python3 -m intelligence_v6.source_state.cli

    python3 -m intelligence_v6.cli.dashboard

    python3 -m intelligence_v6.consumers.cli gate \
      >/dev/null
    ;;

  publish)
    echo "=== V6 TRANSACTIONAL PUBLICATION ==="

    python3 -m unittest discover \
      -s intelligence_v6/tests \
      -t .

    bash scripts/verify_intelligence_v6.sh

    bash scripts/run_v6_transactional.sh

    bash scripts/verify_v6_active.sh
    ;;

  legacy)
    echo "=== V6 LEGACY COMPATIBILITY ==="

    python3 -m intelligence_v6.source_state.cli \
      --legacy

    python3 -m intelligence_v6.cli.dashboard \
      --legacy
    ;;

  *)
    echo "Usage: $0 [consume|publish|legacy]" >&2
    exit 2
    ;;
esac
