#!/usr/bin/env python3
"""VolatiAI V110 fail-closed evidence integration."""

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ACCEPTANCE = ROOT / ".volatiai-acceptance" / "v110"

sys.path.insert(0, str(SCRIPTS))

SCHEMA = "volatiai-integration-v110"

REQUIRED_GATES = [
    "G01_JS_BEHAVIOR",
    "G02_PY_BEHAVIOR",
    "G03_WORKER_SYNTAX",
    "G04_PUBLIC_KV",
    "G05_SECTOR_CONTRACTS",
    "G06_SOURCE_MANIFEST",
    "G07_RELEASE_APPROVAL",
    "G08_DEPLOYMENT_ATTESTATION",
    "G09_RUNTIME_VERIFICATION",
    "G10_REPOSITORY_INTEGRITY",
]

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

def check(name, status, detail=None):
    if status not in ("PASS", "FAIL", "BLOCKED"):
        status = "BLOCKED"

    return {
        "name": name,
        "status": status,
        "detail": detail,
    }

def source_identity():
    from release_authority_v109 import source_manifest

    first = source_manifest()
    second = source_manifest()

    valid = (
        first == second
        and isinstance(first.get("sourceDigest"), str)
        and re.fullmatch(
            r"[a-f0-9]{64}",
            first["sourceDigest"],
        ) is not None
        and first["sourceDigest"]
        == sha256(canonical(first["files"]))
        and first["fileCount"] == len(first["files"])
    )

    return first, check(
        "source_identity",
        "PASS" if valid else "FAIL",
        {
            "digest": first.get("sourceDigest"),
            "fileCount": first.get("fileCount"),
            "recomputed": valid,
        },
    )

def run_existing(script, timeout=180):
    path = SCRIPTS / script

    if not path.is_file():
        return {
            "status": "BLOCKED",
            "reason": "Required script missing",
        }

    try:
        process = subprocess.run(
            [sys.executable, str(path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "BLOCKED",
            "reason": "Execution timed out",
        }

    try:
        report = json.loads(process.stdout)
    except ValueError:
        return {
            "status": "FAIL",
            "reason": "Invalid JSON evidence",
            "exitCode": process.returncode,
        }

    if not isinstance(report, dict):
        return {
            "status": "FAIL",
            "reason": "Evidence is not an object",
        }

    if process.returncode != 0:
        report["executionExitCode"] = process.returncode

    return report

def status_of(report):
    if not isinstance(report, dict):
        return "BLOCKED"

    status = report.get("status")

    if status not in ("PASS", "FAIL", "BLOCKED"):
        return "BLOCKED"

    return status

def evidence_status(report):
    status = status_of(report)

    if status == "PASS" and report.get("approved") is not True:
        return "BLOCKED"

    if status == "PASS" and report.get("executionExitCode", 0) != 0:
        return "FAIL"

    return status

def verify_performance(report, source_digest):
    if report.get("sourceDigest") != source_digest:
        return check(
            "performance_evidence",
            "BLOCKED",
            "Source identity mismatch",
        )

    if report.get("allMeasurementsPassed") is not True:
        return check(
            "performance_evidence",
            "FAIL",
            "Measurements failed",
        )

    if report.get("baselineComparisonVerified") is not True:
        return check(
            "performance_evidence",
            "BLOCKED",
            "Independent baseline comparison missing",
        )

    if report.get("independentProvenanceVerified") is not True:
        return check(
            "performance_evidence",
            "BLOCKED",
            "Independent provenance missing",
        )

    # Self-reported verification flags are insufficient
    # to establish independent trust.
    return check(
        "performance_evidence",
        "BLOCKED",
        "Independent evidence verifier not integrated",
    )

def evaluate(checks):
    statuses = [item["status"] for item in checks]

    if not statuses:
        return "BLOCKED"

    if "FAIL" in statuses:
        return "FAIL"

    if "BLOCKED" in statuses:
        return "BLOCKED"

    return "PASS"

def build_report():
    manifest, source_check = source_identity()

    checks = [source_check]

    semantic = run_existing(
        "semantic_acceptance_v105.py"
    )

    runtime = run_existing(
        "runtime_evidence_v106.py"
    )

    closure = run_existing(
        "evidence_closure_v107.py"
    )

    hardening = run_existing(
        "evidence_hardening_v108.py"
    )

    authority = run_existing(
        "release_authority_v109.py"
    )

    for name, report in [
        ("semantic", semantic),
        ("runtime", runtime),
        ("closure", closure),
        ("hardening", hardening),
        ("authority", authority),
    ]:
        checks.append(check(
            name,
            evidence_status(report),
            {
                "schemaVersion": report.get("schemaVersion"),
                "evidenceDigest": report.get("evidenceDigest"),
                "sourceDigest": report.get("sourceDigest"),
            },
        ))

    performance = run_existing(
        "v110_performance.py"
    )

    checks.append(
        verify_performance(
            performance,
            manifest["sourceDigest"],
        )
    )

    checks.append(check(
        "worker_runtime_contracts",
        "BLOCKED",
        "Independent current Worker execution "
        "evidence not integrated",
    ))

    checks.append(check(
        "cryptographic_authorization",
        "BLOCKED",
        "Independent signature verification "
        "must be established by G07",
    ))

    checks.append(check(
        "deployment_identity",
        "BLOCKED",
        "Authenticated deployment verification "
        "must be established by G08",
    ))

    decision = evaluate(checks)

    # The coordinator is intentionally not an
    # alternative release authority.
    release_approved = False

    return {
        "schemaVersion": SCHEMA,
        "sourceDigest": manifest["sourceDigest"],
        "sourceFileCount": manifest["fileCount"],
        "status": decision,
        "releaseApproved": release_approved,
        "checks": checks,
        "summary": {
            "passed": sum(
                c["status"] == "PASS" for c in checks
            ),
            "failed": sum(
                c["status"] == "FAIL" for c in checks
            ),
            "blocked": sum(
                c["status"] == "BLOCKED" for c in checks
            ),
        },
        "verificationScope": "integration-diagnostic",
    }

def save_report(report):
    ACCEPTANCE.mkdir(parents=True, exist_ok=True)

    payload = canonical(report)
    identifier = sha256(payload)

    destination = ACCEPTANCE / f"{identifier}.json"

    if destination.exists():
        if destination.read_bytes() != payload:
            raise RuntimeError(
                "Content-addressed evidence collision"
            )
    else:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=ACCEPTANCE,
            prefix=".candidate-",
            delete=False,
        ) as handle:
            temporary = pathlib.Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        try:
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)

    if sha256(destination.read_bytes()) != identifier:
        raise RuntimeError(
            "Evidence integrity verification failed"
        )

    return identifier, destination

def main():
    report = build_report()

    identifier, destination = save_report(report)

    print(json.dumps({
        **report,
        "artifactDigest": identifier,
        "artifactPath": str(
            destination.relative_to(ROOT)
        ),
        "artifactVerified": True,
    }, indent=2))

    return 0 if report["releaseApproved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
