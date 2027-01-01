#!/usr/bin/env python3

import hashlib
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

def inspect():
    from release_authority_v109 import source_manifest
    from semantic_acceptance_v105 import build_report as semantic
    from runtime_evidence_v106 import build_report as runtime

    manifest = source_manifest()
    semantic_report = semantic()
    runtime_report = runtime()

    checks = []

    for label, report in [
        ("semantic", semantic_report),
        ("runtime", runtime_report),
    ]:
        for item in report.get("checks", []):
            if item.get("status") != "PASS":
                checks.append({
                    "component": label,
                    "name": item.get("name"),
                    "status": item.get("status"),
                    "detail": item.get("detail"),
                })

    expected = os.environ.get(
        "VOLATIAI_EXPECTED_EVIDENCE_DIGEST"
    )

    result = {
        "schemaVersion": "volatiai-v110-inspection",
        "sourceDigest": manifest["sourceDigest"],
        "sourceFileCount": manifest["fileCount"],
        "semanticStatus": semantic_report.get("status"),
        "runtimeStatus": runtime_report.get("status"),
        "expectedEvidenceConfigured": bool(expected),
        "unresolvedChecks": checks,
        "releaseApproved": False,
        "verificationScope": "diagnostic-only",
    }

    print(json.dumps(result, indent=2))

    return 0 if not checks else 2

if __name__ == "__main__":
    raise SystemExit(inspect())
