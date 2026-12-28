#!/usr/bin/env python3

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = [
    "offline_public_readonly",
    "offline_invalid_auth",
    "transaction_partial_rollback",
]

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, env):
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def main():
    candidate = os.environ.get("VOLATIAI_CANDIDATE")

    if not candidate:
        raise RuntimeError("VOLATIAI_CANDIDATE missing")

    candidate = Path(candidate).resolve()

    env = dict(os.environ)

    run(
        ["node", "--test", "tests/worker_offline_v7.test.mjs"],
        env,
    )

    run(
        [
            "python3",
            "-m",
            "unittest",
            "discover",
            "-s",
            "tests",
            "-p",
            "test_transaction_faults_v7.py",
            "-v",
        ],
        env,
    )

    report = {
        "schema": "volatiai.validation.evidence.v7",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "candidate": str(candidate),
        "candidate_hashes": {
            "slow": sha256(candidate / "workers/sector-slow/src/index.js"),
            "dense": sha256(candidate / "workers/sector-dense/src/index.js"),
        },
        "status": "passed",
        "executed_suites": [
            "worker_offline_v7",
            "transaction_faults_v7",
        ],
    }

    directory = Path(tempfile.mkdtemp(
        prefix="volatiai-evidence-v7-"
    ))

    output = directory / "evidence.json"

    output.write_text(
        json.dumps(report, indent=2) + "\n"
    )

    print("Evidence report:", output)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("VALIDATION FAILED:", exc, file=sys.stderr)
        sys.exit(1)
