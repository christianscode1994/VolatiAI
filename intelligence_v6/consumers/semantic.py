"""Independent semantic release-gate reproduction."""

import json
import subprocess
import sys
from pathlib import Path


def verify_semantic_gate(gate):
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "intelligence_v6.release_gate_v2",
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise ValueError(
            f"Semantic gate exited {result.returncode}"
        )

    try:
        reproduced = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise ValueError(
            "Semantic gate produced invalid JSON"
        ) from error

    expected = reproduced.get("metadata_hash")
    actual = gate.get("metadata_hash")

    if not isinstance(expected, str) or expected != actual:
        raise ValueError(
            "Independent semantic metadata hash mismatch"
        )

    semantic = reproduced.get("semantic", {})

    if (
        semantic.get("status") != "PASS"
        or semantic.get("publication_allowed") is not True
    ):
        raise ValueError(
            "Independent semantic gate not passed"
        )

    return True
