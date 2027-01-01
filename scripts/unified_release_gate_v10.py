#!/usr/bin/env python3
"""
VolatiAI v10 Unified Release Acceptance Engine.

Default mode:
    Local pre-release verification.

Strict mode:
    Requires independent approval, deployment,
    and runtime evidence.

No commits, pushes, deployments, or KV mutations.
"""

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent

JS_TESTS = [
    "tests/fetch_hardening.test.mjs",
    "tests/resource_acceptance.test.mjs",
    "tests/resource_efficiency.test.mjs",
    "tests/resource_efficiency_v2.test.mjs",
    "tests/resource_runtime_v3.test.mjs",
]

PY_TESTS = [
    "tests/test_contradiction_resolution.py",
    "tests/test_intelligence_adapters.py",
    "tests/test_intelligence_core.py",
    "tests/test_open_integration.py",
    "tests/test_portable_collectors.py",
    "tests/test_repository_conformance.py",
    "tests/test_reputation.py",
    "tests/test_resolution_edges.py",
    "tests/test_self_correction.py",
    "tests/test_stateless_trust.py",
    "tests/test_stateless_trust_parents.py",
    "tests/test_trust_checkpoint.py",
]

results = []

def record(name, status, detail):
    entry = {
        "gate": name,
        "status": status,
        "detail": detail,
    }

    results.append(entry)

    print(
        f"[{status}] {name}: {detail}",
        flush=True,
    )

def run(command, timeout=120):
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            },
        )

        return (
            result.returncode == 0,
            (result.stdout + result.stderr)[-12000:],
        )

    except subprocess.TimeoutExpired:
        return False, "Execution timeout"

    except OSError as error:
        return False, str(error)

def require_files(paths):
    return [
        name for name in paths
        if not (ROOT / name).is_file()
    ]

def gate_js():
    missing = require_files(JS_TESTS)

    if missing:
        record("G01_JS_BEHAVIOR", "FAIL",
               f"Missing tests: {missing}")
        return

    ok, output = run(
        ["node", "--test", *JS_TESTS],
        timeout=180,
    )

    record(
        "G01_JS_BEHAVIOR",
        "PASS" if ok else "FAIL",
        "Selected JavaScript tests passed"
        if ok else output[-2000:],
    )

def gate_python():
    missing = require_files(PY_TESTS)

    if missing:
        record("G02_PY_BEHAVIOR", "FAIL",
               f"Missing tests: {missing}")
        return

    ok, output = run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            *PY_TESTS,
        ],
        timeout=180,
    )

    record(
        "G02_PY_BEHAVIOR",
        "PASS" if ok else "FAIL",
        "Selected Python tests passed"
        if ok else output[-2000:],
    )

def gate_worker_syntax():
    workers = sorted(
        p for p in (ROOT / "workers").rglob("*")
        if p.is_file()
        and p.suffix in {".js", ".mjs", ".cjs"}
        and "node_modules" not in p.parts
        and ".wrangler" not in p.parts
    )

    if not workers:
        record(
            "G03_WORKER_SYNTAX",
            "FAIL",
            "No Worker JavaScript files found",
        )
        return

    failures = []

    for worker in workers:
        relative = str(worker.relative_to(ROOT))

        ok, output = run(
            ["node", "--check", relative],
            timeout=20,
        )

        if not ok:
            failures.append({
                "file": relative,
                "error": output[-500:],
            })

    record(
        "G03_WORKER_SYNTAX",
        "PASS" if not failures else "FAIL",
        f"Checked {len(workers)} files; "
        f"failures={failures[:10]}",
    )

def gate_public_kv():
    required = [
        "tests/fetch_hardening.test.mjs",
        "tests/resource_acceptance.test.mjs",
        "tests/resource_runtime_v3.test.mjs",
    ]

    missing = require_files(required)

    if missing:
        record(
            "G04_PUBLIC_KV",
            "FAIL",
            f"Missing tests: {missing}",
        )
        return

    ok, output = run(
        ["node", "--test", *required],
        timeout=120,
    )

    record(
        "G04_PUBLIC_KV",
        "PASS" if ok else "FAIL",
        "Existing KV safety tests passed"
        if ok else output[-2000:],
    )

def gate_sector_contracts():
    from release_authority_v109 import build_report

    report = build_report()

    record(
        "G05_SECTOR_CONTRACTS",
        report["status"],
        {
            "sourceDigest": report["sourceDigest"],
            "closureDigest": report["closureDigest"],
            "hardeningDigest": report["hardeningDigest"],
            "artifactVerified": report["artifactVerified"],
            "sourceIdentityMatches":
                report["sourceIdentityMatches"],
            "decision": report["decision"],
        },
    )


def source_manifest():
    command = [
        "git",
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
    ]

    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        check=True,
    )

    paths = sorted(set(
        p.decode("utf-8", "surrogateescape")
        for p in result.stdout.split(b"\0")
        if p
    ))

    entries = []

    for name in paths:
        file = ROOT / name

        if not file.is_file() or file.is_symlink():
            continue

        if name.startswith((
            ".git/",
            ".wrangler/",
            "node_modules/",
        )):
            continue

        digest = hashlib.sha256(
            file.read_bytes()
        ).hexdigest()

        entries.append({
            "path": name,
            "sha256": digest,
        })

    encoded = json.dumps(
        entries,
        sort_keys=True,
        separators=(",", ":"),
    ).encode()

    return {
        "algorithm": "sha256",
        "sourceDigest": hashlib.sha256(
            encoded
        ).hexdigest(),
        "fileCount": len(entries),
        "files": entries,
    }

def gate_manifest():
    try:
        from release_authority_v109 import source_manifest

        first = source_manifest()
        second = source_manifest()

        if first != second:
            raise ValueError(
                "Nondeterministic canonical manifest"
            )

        if not first.get("files"):
            raise ValueError(
                "Empty canonical source manifest"
            )

        record(
            "G06_SOURCE_MANIFEST",
            "PASS",
            {
                "schemaVersion": first["schemaVersion"],
                "sourceDigest": first["sourceDigest"],
                "fileCount": first["fileCount"],
            },
        )

        return first

    except Exception as error:
        record(
            "G06_SOURCE_MANIFEST",
            "FAIL",
            str(error),
        )
        return None


def gate_approval(manifest):
    from pathlib import Path as _Path
    import json as _json
    import os as _os
    import sys as _sys

    scripts_dir = str(_Path(__file__).resolve().parent)
    if scripts_dir not in _sys.path:
        _sys.path.insert(0, scripts_dir)

    from cryptographic_release_v11 import verify_release

    approval_path = ROOT / ".volatiai-acceptance" / "release-approval.json"
    if not approval_path.exists():
        record(
            "G07_RELEASE_APPROVAL",
            "BLOCKED",
            "No independently verified release approval",
        )
        return

    keyring_path = _os.environ.get("VOLATIAI_RELEASE_KEYRING_PATH")
    revocations_path = _os.environ.get("VOLATIAI_RELEASE_REVOCATIONS_PATH")
    expected_evidence = _os.environ.get("VOLATIAI_EXPECTED_EVIDENCE_DIGEST")

    if not keyring_path or not revocations_path or not expected_evidence:
        record(
            "G07_RELEASE_APPROVAL",
            "BLOCKED",
            {
                "reason": "Missing independent trust inputs",
                "missingEnv": [
                    k for k, v in (
                        ("VOLATIAI_RELEASE_KEYRING_PATH", keyring_path),
                        ("VOLATIAI_RELEASE_REVOCATIONS_PATH", revocations_path),
                        ("VOLATIAI_EXPECTED_EVIDENCE_DIGEST", expected_evidence),
                    ) if not v
                ],
            },
        )
        return

    try:
        approval = _json.loads(approval_path.read_text(encoding="utf-8"))
        keyring = _json.loads(_Path(keyring_path).read_text(encoding="utf-8"))
        revocations = _json.loads(_Path(revocations_path).read_text(encoding="utf-8"))
        verified = verify_release(
            approval=approval,
            keyring=keyring,
            revocations=revocations,
            expected_source=manifest["sourceDigest"],
            expected_evidence=expected_evidence,
        )
        record("G07_RELEASE_APPROVAL", "PASS", verified)
    except Exception as exc:
        record("G07_RELEASE_APPROVAL", "FAIL", str(exc))

def gate_deployment():
    import json as _json
    import os as _os
    import subprocess as _subprocess

    required = [
        "CLOUDFLARE_API_TOKEN",
        "CLOUDFLARE_ACCOUNT_ID",
        "VOLATIAI_WORKER_NAME",
        "VOLATIAI_EXPECTED_DEPLOYMENT_ID",
        "VOLATIAI_EXPECTED_VERSION_ID",
    ]
    missing = [n for n in required if not _os.environ.get(n)]

    if missing:
        record(
            "G08_DEPLOYMENT_ATTESTATION",
            "BLOCKED",
            {
                "reason": "Missing deployment credentials",
                "missing": missing,
            },
        )
        return

    try:
        result = _subprocess.run(
            ["python3", "scripts/verify_cloudflare_deployment_v11.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (_os.error if False else Exception) as exc:
        record(
            "G08_DEPLOYMENT_ATTESTATION",
            "BLOCKED",
            f"Verifier invocation failed: {exc}",
        )
        return

    if result.returncode != 0 and not result.stdout.strip():
        record(
            "G08_DEPLOYMENT_ATTESTATION",
            "BLOCKED",
            {
                "reason": "Verifier exited nonzero with no output",
                "exitCode": result.returncode,
                "stderr": result.stderr[-500:],
            },
        )
        return

    try:
        payload = _json.loads(result.stdout)
    except _json.JSONDecodeError:
        record(
            "G08_DEPLOYMENT_ATTESTATION",
            "BLOCKED",
            {
                "reason": "Verifier output not valid JSON",
                "stdoutHead": result.stdout[:500],
            },
        )
        return

    if payload.get("verified") is True and payload.get("status") == "PASS":
        record(
            "G08_DEPLOYMENT_ATTESTATION",
            "PASS",
            payload,
        )
    else:
        record(
            "G08_DEPLOYMENT_ATTESTATION",
            "BLOCKED",
            payload,
        )

def gate_runtime():
    import json as _json
    import os as _os
    import urllib.request as _urllib

    worker = _os.environ.get("VOLATIAI_WORKER_NAME")
    if not worker:
        record(
            "G09_RUNTIME_VERIFICATION",
            "BLOCKED",
            "VOLATIAI_WORKER_NAME not set",
        )
        return

    base_url = _os.environ.get(
        "VOLATIAI_WORKER_URL",
        f"https://{worker}.fourieranalys.workers.dev",
    )
    url = f"{base_url}/.well-known/volatiai-build.json"

    # Cloudflare's bot management blocks Python-urllib's UA/TLS fingerprint.
    # curl is a known-good client from this environment — use it via subprocess.
    import subprocess as _subprocess

    try:
        curl_result = _subprocess.run(
            [
                "curl", "-sS", "-f",
                "--max-time", "15",
                "-H", "Accept: application/json",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except Exception as exc:
        record(
            "G09_RUNTIME_VERIFICATION",
            "BLOCKED",
            {
                "reason": "curl invocation failed",
                "url": url,
                "error": str(exc),
            },
        )
        return

    if curl_result.returncode != 0:
        record(
            "G09_RUNTIME_VERIFICATION",
            "BLOCKED",
            {
                "reason": "Endpoint request failed (curl)",
                "url": url,
                "exitCode": curl_result.returncode,
                "stderr": curl_result.stderr[-300:],
            },
        )
        return

    body = curl_result.stdout

    try:
        payload = _json.loads(body)
    except _json.JSONDecodeError:
        record(
            "G09_RUNTIME_VERIFICATION",
            "BLOCKED",
            {
                "reason": "Response not valid JSON",
                "url": url,
                "bodyHead": body[:300],
            },
        )
        return

    from release_authority_v109 import source_manifest as _canonical_manifest
    manifest = _canonical_manifest()
    expected_digest = manifest["sourceDigest"]
    served_digest = payload.get("sourceDigest")

    if served_digest != expected_digest:
        record(
            "G09_RUNTIME_VERIFICATION",
            "FAIL",
            {
                "reason": "Source digest mismatch",
                "served": served_digest,
                "expected": expected_digest,
                "url": url,
            },
        )
        return

    record(
        "G09_RUNTIME_VERIFICATION",
        "PASS",
        {
            "sourceDigest": served_digest,
            "buildTime": payload.get("buildTime"),
            "workerName": payload.get("workerName"),
            "url": url,
            "verificationScope": "worker-runtime-attestation",
        },
    )

def gate_repository():
    ok, output = run(
        ["git", "diff", "--check"],
        timeout=30,
    )

    if not ok:
        record(
            "G10_REPOSITORY_INTEGRITY",
            "FAIL",
            output[-2000:],
        )
        return

    ok, output = run(
        ["git", "status", "--porcelain"],
        timeout=30,
    )

    if not ok:
        record(
            "G10_REPOSITORY_INTEGRITY",
            "FAIL",
            output[-2000:],
        )
        return

    record(
        "G10_REPOSITORY_INTEGRITY",
        "PASS",
        "Git inspection and tracked whitespace "
        "validation completed; "
        "this does not establish full test coverage",
    )

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--strict",
        action="store_true",
        help="Require every release gate to pass",
    )

    parser.add_argument(
        "--report",
        default="",
        help="Optional JSON report path",
    )

    args = parser.parse_args()

    print("=== VOLATIAI V10 ACCEPTANCE ===")

    started = time.time()

    gate_js()
    gate_python()
    gate_worker_syntax()
    gate_public_kv()
    gate_sector_contracts()

    manifest = gate_manifest()

    gate_approval(manifest)
    gate_deployment()
    gate_runtime()
    gate_repository()

    failures = [
        item for item in results
        if item["status"] == "FAIL"
    ]

    blocked = [
        item for item in results
        if item["status"] == "BLOCKED"
    ]

    passed = [
        item for item in results
        if item["status"] == "PASS"
    ]

    release_ready = (
        not failures
        and not blocked
        and len(results) == 10
    )

    report = {
        "schemaVersion": "volatiai-acceptance-v10",
        "generatedAt": datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat(),
        "sourceDigest": (
            manifest["sourceDigest"]
            if manifest else None
        ),
        "releaseReady": release_ready,
        "summary": {
            "passed": len(passed),
            "failed": len(failures),
            "blocked": len(blocked),
            "total": len(results),
        },
        "durationSeconds": round(
            time.time() - started, 3
        ),
        "gates": results,
    }

    print()
    print(json.dumps(
        report["summary"],
        indent=2,
    ))

    print(
        "RELEASE:",
        "APPROVED" if release_ready else "BLOCKED",
    )

    if args.report:
        destination = pathlib.Path(args.report)

        destination.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        destination.write_text(
            json.dumps(report, indent=2) + "\n"
        )

    if failures:
        sys.exit(1)

    if args.strict and not release_ready:
        sys.exit(2)

    print(
        "Local checks completed; "
        "release authorization is not implied."
    )

if __name__ == "__main__":
    main()
