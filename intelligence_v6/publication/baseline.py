"""Verify V6 baseline against immutable Git content."""

import hashlib
import json
import subprocess
from pathlib import Path


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()


def verify_baseline(path):
    baseline = json.loads(
        Path(path).read_text(encoding="utf-8")
    )

    supplied = baseline["baseline_sha256"]

    payload = {
        key: value
        for key, value in baseline.items()
        if key != "baseline_sha256"
    }

    computed = hashlib.sha256(
        canonical(payload)
    ).hexdigest()

    if computed != supplied:
        raise ValueError("Baseline hash mismatch")

    commit = baseline["git_commit"]

    raw = subprocess.check_output([
        "git",
        "show",
        f"{commit}:data/metadata.json",
    ])

    metadata = json.loads(raw)

    relationships = sorted(
        relationship["key"]
        for relationship in metadata["relationships"]
    )

    hashes = sorted(metadata["snapshot_hashes"])

    if relationships != baseline["relationships"]:
        raise ValueError("Git relationship mismatch")

    if hashes != baseline["snapshot_hashes"]:
        raise ValueError("Git snapshot mismatch")

    return baseline
