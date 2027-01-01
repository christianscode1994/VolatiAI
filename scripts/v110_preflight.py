#!/usr/bin/env python3

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

REQUIRED = [
    "VOLATIAI_RELEASE_KEYRING_PATH",
    "VOLATIAI_RELEASE_REVOCATIONS_PATH",
    "VOLATIAI_EXPECTED_EVIDENCE_DIGEST",
    "CLOUDFLARE_API_TOKEN",
    "CLOUDFLARE_ACCOUNT_ID",
    "VOLATIAI_WORKER_NAME",
    "VOLATIAI_EXPECTED_DEPLOYMENT_ID",
    "VOLATIAI_EXPECTED_VERSION_ID",
]

def check(name, condition, detail):
    status = "PASS" if condition else "BLOCKED"
    return {
        "name": name,
        "status": status,
        "detail": detail,
    }

def main():
    results = []

    for name in REQUIRED:
        value = os.environ.get(name, "")

        results.append(check(
            name,
            bool(value),
            "configured" if value else "missing",
        ))

    evidence = os.environ.get(
        "VOLATIAI_EXPECTED_EVIDENCE_DIGEST", ""
    )

    results.append(check(
        "evidence_digest_format",
        bool(re.fullmatch(r"[0-9a-fA-F]{64}", evidence)),
        "valid SHA-256 format"
        if re.fullmatch(r"[0-9a-fA-F]{64}", evidence)
        else "missing or invalid digest",
    ))

    for name in [
        "VOLATIAI_RELEASE_KEYRING_PATH",
        "VOLATIAI_RELEASE_REVOCATIONS_PATH",
    ]:
        value = os.environ.get(name)

        results.append(check(
            name + "_exists",
            bool(value and pathlib.Path(value).is_file()),
            "file exists"
            if value and pathlib.Path(value).is_file()
            else "file unavailable",
        ))

    required_scripts = [
        "scripts/semantic_acceptance_v105.py",
        "scripts/runtime_evidence_v106.py",
        "scripts/evidence_closure_v107.py",
        "scripts/evidence_hardening_v108.py",
        "scripts/release_authority_v109.py",
        "scripts/unified_release_gate_v10.py",
        "scripts/verify_cloudflare_deployment_v11.py",
    ]

    for path in required_scripts:
        results.append(check(
            path,
            (ROOT / path).is_file(),
            "present" if (ROOT / path).is_file()
            else "missing",
        ))

    process = subprocess.run(
        ["git", "diff", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    results.append(check(
        "git_diff_check",
        process.returncode == 0,
        process.stderr.strip() or "completed",
    ))

    passed = sum(
        x["status"] == "PASS" for x in results
    )

    report = {
        "schemaVersion": "volatiai-v110-preflight",
        "scope": "configuration-and-file-presence",
        "releaseApproved": False,
        "cryptographicVerificationPerformed": False,
        "deploymentVerificationPerformed": False,
        "passed": passed,
        "blocked": len(results) - passed,
        "checks": results,
    }

    print(json.dumps(report, indent=2))

    return 0 if passed == len(results) else 2

if __name__ == "__main__":
    sys.exit(main())
