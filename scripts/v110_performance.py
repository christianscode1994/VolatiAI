#!/usr/bin/env python3

import hashlib
import json
import os
import pathlib
import statistics
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from release_authority_v109 import source_manifest

REPETITIONS = 7
THRESHOLD = 1.25

COMMANDS = [
    [
        "node",
        "--test",
        "tests/resource_efficiency.test.mjs",
        "tests/resource_efficiency_v2.test.mjs",
        "tests/resource_runtime_v3.test.mjs",
        "tests/resource_acceptance.test.mjs",
    ],
    [
        sys.executable,
        "-m",
        "unittest",
        "discover",
        "-s",
        "tests",
        "-p",
        "test_semantic_acceptance_v105.py",
    ],
]

def measure(command):
    start = time.monotonic()

    try:
        process = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )

        return {
            "seconds": round(
                time.monotonic() - start, 6
            ),
            "exitCode": process.returncode,
            "timedOut": False,
        }

    except subprocess.TimeoutExpired:
        return {
            "seconds": None,
            "exitCode": None,
            "timedOut": True,
        }

def main():
    manifest = source_manifest()
    results = []

    for command in COMMANDS:
        samples = [
            measure(command)
            for _ in range(REPETITIONS)
        ]

        valid = [
            sample["seconds"]
            for sample in samples
            if sample["exitCode"] == 0
            and not sample["timedOut"]
        ]

        complete = len(valid) == REPETITIONS

        results.append({
            "command": command,
            "status": "PASS" if complete else "FAIL",
            "samples": samples,
            "medianSeconds": (
                statistics.median(valid)
                if complete else None
            ),
            "minimumSeconds": (
                min(valid) if complete else None
            ),
            "maximumSeconds": (
                max(valid) if complete else None
            ),
            "repetitions": REPETITIONS,
            "measurementScope": "local-subprocess",
        })

    report = {
        "schemaVersion": "volatiai-performance-v110",
        "sourceDigest": manifest["sourceDigest"],
        "sourceFileCount": manifest["fileCount"],
        "threshold": THRESHOLD,
        "measurements": results,
        "allMeasurementsPassed": all(
            item["status"] == "PASS"
            for item in results
        ),
        "baselineComparisonVerified": False,
        "independentProvenanceVerified": False,
        "releaseApproved": False,
    }

    print(json.dumps(report, indent=2))

    return 0 if report["allMeasurementsPassed"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
