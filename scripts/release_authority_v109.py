#!/usr/bin/env python3
"""VolatiAI v10.9 unified evidence authority."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SOURCE_ROOTS = (
    "workers",
    "scripts",
    "config",
    "schemas",
    "resource_efficiency",
    "intelligence_core",
)

EXCLUDED = {
    ".git",
    "node_modules",
    ".wrangler",
    "__pycache__",
    ".pytest_cache",
    ".venv",
}

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

def sha256(value):
    return hashlib.sha256(value).hexdigest()

def source_manifest(root=ROOT):
    root = Path(root)
    files = []

    for directory in SOURCE_ROOTS:
        base = root / directory

        if not base.is_dir():
            continue

        for path in base.rglob("*"):
            if not path.is_file() or path.is_symlink():
                continue

            relative = path.relative_to(root)

            if any(
                component in EXCLUDED
                for component in relative.parts
            ):
                continue

            if path.suffix in {
                ".pyc", ".log", ".bak"
            }:
                continue

            if ".bak" in path.name:
                continue

            if path.name == "build-info.js":
                continue

            files.append({
                "path": relative.as_posix(),
                "sha256": sha256(path.read_bytes()),
            })

    files.sort(key=lambda item: item["path"])

    return {
        "schemaVersion": "volatiai-source-v109",
        "scope": list(SOURCE_ROOTS),
        "fileCount": len(files),
        "sourceDigest": sha256(canonical(files)),
        "files": files,
    }

def combine_decisions(closure, hardening):
    required = (closure, hardening)

    if any(
        not isinstance(item, dict)
        for item in required
    ):
        return {
            "status": "BLOCKED",
            "approved": False,
            "reason": "Missing verification evidence",
        }

    statuses = [
        item.get("status")
        for item in required
    ]

    if any(
        status not in {"PASS", "FAIL", "BLOCKED"}
        for status in statuses
    ):
        return {
            "status": "BLOCKED",
            "approved": False,
            "reason": "Invalid verification status",
        }

    if "FAIL" in statuses:
        status = "FAIL"
    elif "BLOCKED" in statuses:
        status = "BLOCKED"
    elif all(
        item.get("approved") is True
        for item in required
    ):
        status = "PASS"
    else:
        status = "BLOCKED"

    return {
        "status": status,
        "approved": status == "PASS",
        "closureStatus": statuses[0],
        "hardeningStatus": statuses[1],
    }

def verify_artifact(report):
    from evidence_hardening_v108 import verify_cas

    identifier = report.get("evidenceDigest")

    return (
        isinstance(identifier, str)
        and verify_cas(identifier)
        and report.get("evidenceVerified") is True
    )

def build_report():
    from evidence_closure_v107 import (
        build_report as closure_report,
    )
    from evidence_hardening_v108 import (
        build_report as hardening_report,
    )

    manifest = source_manifest()

    closure = closure_report()
    hardening = hardening_report()

    decision = combine_decisions(
        closure,
        hardening,
    )

    artifact_verified = verify_artifact(
        hardening
    )

    source_matches = (
        hardening.get("sourceDigest")
        == manifest["sourceDigest"]
    )

    if not artifact_verified or not source_matches:
        decision = {
            **decision,
            "status": "FAIL",
            "approved": False,
            "reason": (
                "Evidence integrity or source "
                "identity mismatch"
            ),
        }

    return {
        "schemaVersion": "volatiai-authority-v109",
        "status": decision["status"],
        "approved": decision["approved"],
        "sourceDigest": manifest["sourceDigest"],
        "sourceFileCount": manifest["fileCount"],
        "closureDigest": closure.get("evidenceDigest"),
        "hardeningDigest": hardening.get("evidenceDigest"),
        "artifactVerified": artifact_verified,
        "sourceIdentityMatches": source_matches,
        "decision": decision,
        "cryptographicApprovalVerified": False,
        "deploymentVerified": False,
        "runtimeIdentityVerified": False,
    }

def main():
    report = build_report()

    print(json.dumps(report, indent=2))

    return 0 if report["approved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())


def build_report_from_evidence(
    closure,
    hardening,
    manifest=None,
):
    """Verify supplied evidence without rerunning producers."""

    if manifest is None:
        manifest = source_manifest()

    if not isinstance(closure, dict):
        closure = {
            "status": "BLOCKED",
            "approved": False,
        }

    if not isinstance(hardening, dict):
        hardening = {
            "status": "BLOCKED",
            "approved": False,
        }

    decision = combine_decisions(
        closure,
        hardening,
    )

    artifact_verified = verify_artifact(
        hardening
    )

    source_matches = (
        hardening.get("sourceDigest")
        == manifest.get("sourceDigest")
    )

    if not artifact_verified or not source_matches:
        decision = {
            **decision,
            "status": "FAIL",
            "approved": False,
            "reason": (
                "Evidence integrity or source "
                "identity mismatch"
            ),
        }

    return {
        "schemaVersion": "volatiai-authority-v109",
        "status": decision["status"],
        "approved": decision["approved"],
        "sourceDigest": manifest.get("sourceDigest"),
        "sourceFileCount": manifest.get("fileCount"),
        "closureDigest": closure.get("evidenceDigest"),
        "hardeningDigest": hardening.get("evidenceDigest"),
        "artifactVerified": artifact_verified,
        "sourceIdentityMatches": source_matches,
        "decision": decision,
        "cryptographicApprovalVerified": False,
        "deploymentVerified": False,
        "runtimeIdentityVerified": False,
    }
