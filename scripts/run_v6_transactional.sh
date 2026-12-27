#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

python3 - <<'PY'
from intelligence_v6.publication.integrated import (
    generate_candidate,
)

release_id = generate_candidate(
    snapshot="data/graph_snapshot.json",
    baseline="data/metadata.json",
    destination="data/v6-publications",
)

print("Published V6 release:", release_id)
PY

python3 -m intelligence_v6.publication.cli \
  active --destination data/v6-publications
