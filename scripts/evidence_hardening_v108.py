#!/usr/bin/env python3
"""VolatiAI v10.8 content-addressed evidence hardening."""

import hashlib
import json
import math
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CAS = ROOT / ".volatiai-acceptance" / "cas-v108"

SOURCE_ROOTS = [
    "workers",
    "scripts",
    "config",
    "schemas",
    "resource_efficiency",
    "intelligence_core",
]

EXCLUDED_PARTS = {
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

def digest(value):
    return sha256(canonical(value))

def load(path):
    try:
        return json.loads(
            pathlib.Path(path).read_text(
                encoding="utf-8"
            )
        )
    except (OSError, ValueError):
        return None

def check(name, status, detail):
    if status not in {"PASS", "FAIL", "BLOCKED"}:
        raise ValueError("Invalid status")

    return {
        "name": name,
        "status": status,
        "detail": detail,
    }

def source_manifest():
    entries = []

    for root_name in SOURCE_ROOTS:
        base = ROOT / root_name

        if not base.is_dir():
            continue

        for path in base.rglob("*"):
            if not path.is_file():
                continue

            relative = path.relative_to(ROOT)

            if any(
                part in EXCLUDED_PARTS
                for part in relative.parts
            ):
                continue

            if path.is_symlink():
                continue

            if path.suffix in {
                ".pyc", ".log", ".bak"
            }:
                continue

            if ".bak" in path.name:
                continue

            entries.append({
                "path": relative.as_posix(),
                "sha256": sha256(path.read_bytes()),
            })

    entries.sort(key=lambda x: x["path"])

    return {
        "schemaVersion": "volatiai-source-v108",
        "scope": SOURCE_ROOTS,
        "fileCount": len(entries),
        "files": entries,
        "sourceDigest": digest(entries),
    }

def persist_cas(document, directory=CAS):
    """Write immutable content-addressed evidence."""

    payload = canonical(document)
    identifier = sha256(payload)

    directory = pathlib.Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    destination = directory / (
        identifier + ".json"
    )

    if destination.exists():
        existing = destination.read_bytes()

        if existing != payload:
            raise RuntimeError(
                "Content-address collision or corruption"
            )

        return identifier, destination

    fd, temporary = tempfile.mkstemp(
        prefix=".candidate-",
        dir=directory,
    )

    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

        os.link(temporary, destination)

    except FileExistsError:
        if destination.read_bytes() != payload:
            raise RuntimeError(
                "Conflicting content-addressed artifact"
            )

    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    return identifier, destination

def verify_cas(identifier, directory=CAS):
    if not isinstance(identifier, str):
        return False

    if len(identifier) != 64:
        return False

    if any(c not in "0123456789abcdef"
           for c in identifier):
        return False

    path = pathlib.Path(directory) / (
        identifier + ".json"
    )

    if not path.is_file():
        return False

    return sha256(path.read_bytes()) == identifier

def verify_baseline(candidate, baseline):
    if not isinstance(candidate, dict):
        return check(
            "baseline_comparison",
            "BLOCKED",
            "Candidate measurements unavailable",
        )

    if not isinstance(baseline, dict):
        return check(
            "baseline_comparison",
            "BLOCKED",
            "Approved baseline unavailable",
        )

    if baseline.get("approved") is not True:
        return check(
            "baseline_comparison",
            "BLOCKED",
            "Baseline not approved",
        )

    old = baseline.get("measurements")
    new = candidate.get("measurements")

    if not isinstance(old, list) or not old:
        return check(
            "baseline_comparison",
            "BLOCKED",
            "Baseline measurements missing",
        )

    if not isinstance(new, list) or not new:
        return check(
            "baseline_comparison",
            "BLOCKED",
            "Candidate measurements missing",
        )

    if len(old) != len(new):
        return check(
            "baseline_comparison",
            "BLOCKED",
            "Measurement suite mismatch",
        )

    comparisons = []

    for baseline_item, candidate_item in zip(old, new):
        if (
            baseline_item.get("command")
            != candidate_item.get("command")
        ):
            return check(
                "baseline_comparison",
                "BLOCKED",
                "Measurement command mismatch",
            )

        previous = baseline_item.get("wallSeconds")
        current = candidate_item.get("wallSeconds")

        if (
            isinstance(previous, bool)
            or not isinstance(previous, (int, float))
            or not math.isfinite(previous)
            or previous <= 0
        ):
            return check(
                "baseline_comparison",
                "BLOCKED",
                "Invalid baseline measurement",
            )

        if (
            isinstance(current, bool)
            or not isinstance(current, (int, float))
            or not math.isfinite(current)
            or current < 0
        ):
            return check(
                "baseline_comparison",
                "FAIL",
                "Invalid candidate measurement",
            )

        if (
            candidate_item.get("exitCode") != 0
            or candidate_item.get("timedOut") is not False
        ):
            return check(
                "baseline_comparison",
                "FAIL",
                "Candidate execution unsuccessful",
            )

        ratio = current / previous

        comparisons.append({
            "command": candidate_item["command"],
            "ratio": ratio,
            "threshold": 1.25,
        })

    return check(
        "baseline_comparison",
        "PASS" if all(
            item["ratio"] <= item["threshold"]
            for item in comparisons
        ) else "FAIL",
        {
            "comparisons": comparisons,
            "note": (
                "Timing comparison only; "
                "production KV and Worker CPU "
                "not measured"
            ),
        },
    )

def verify_producer_evidence():
    path = (
        ROOT / "tests"
        / "producer_route_evidence_v108.json"
    )

    evidence = load(path)

    required = {
        "books",
        "finance",
        "security",
        "weather",
    }

    if not isinstance(evidence, dict):
        return check(
            "producer_verification",
            "BLOCKED",
            "Executable producer evidence unavailable",
        )

    missing = sorted(required - set(evidence))

    if missing:
        return check(
            "producer_verification",
            "BLOCKED",
            {
                "missing": missing,
            },
        )

    return check(
        "producer_verification",
        "BLOCKED",
        "Fixture declarations alone cannot prove "
        "route authorization or KV mutation behavior",
    )

def verify_observation_evidence():
    contracts = load(
        ROOT / "config/sector_contracts.json"
    )

    observations = load(
        ROOT / "tests/sector_observations.json"
    )

    if not isinstance(contracts, dict):
        return check(
            "observation_contracts",
            "BLOCKED",
            "Contract registry unavailable",
        )

    if not isinstance(observations, list):
        return check(
            "observation_contracts",
            "BLOCKED",
            "Controlled observations unavailable",
        )

    failures = []
    checked = 0

    for observation in observations:
        if not isinstance(observation, dict):
            failures.append("Malformed observation")
            continue

        sector = observation.get("sector")
        contract = contracts.get(sector)

        if not isinstance(contract, dict):
            failures.append(
                f"Missing contract: {sector}"
            )
            continue

        value = observation.get("value")
        kind = contract.get("type")

        if kind == "number":
            valid = (
                not isinstance(value, bool)
                and isinstance(value, (int, float))
                and math.isfinite(value)
            )

            if valid and "min" in contract:
                valid = value >= contract["min"]

            if valid and "max" in contract:
                valid = value <= contract["max"]

        elif kind == "enum":
            valid = (
                isinstance(contract.get("values"), list)
                and value in contract["values"]
            )

        else:
            valid = False

        if not valid:
            failures.append(
                f"Invalid observation: {sector}"
            )

        checked += 1

    return check(
        "observation_contracts",
        "FAIL" if failures else "BLOCKED",
        {
            "checked": checked,
            "failures": failures,
            "reason": (
                "Controlled fixture checks alone "
                "do not establish live Worker correctness"
            ),
        },
    )

def verify_kv_behavior():
    tests = [
        "tests/fetch_hardening.test.mjs",
        "tests/resource_acceptance.test.mjs",
        "tests/resource_runtime_v3.test.mjs",
    ]

    if any(
        not (ROOT / name).is_file()
        for name in tests
    ):
        return check(
            "kv_behavior",
            "BLOCKED",
            "Required KV tests missing",
        )

    try:
        result = subprocess.run(
            ["node", "--test", *tests],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )

    except (OSError, subprocess.TimeoutExpired):
        return check(
            "kv_behavior",
            "FAIL",
            "KV tests could not complete",
        )

    return check(
        "kv_behavior",
        "PASS" if result.returncode == 0
        else "FAIL",
        {
            "exitCode": result.returncode,
            "scope": "existing-mocked-KV-tests",
            "routeCoverageComplete": False,
        },
    )

def build_report():
    source = source_manifest()

    checks = [
        verify_producer_evidence(),
        verify_observation_evidence(),
        verify_kv_behavior(),
    ]

    statuses = [
        item["status"] for item in checks
    ]

    approved = bool(statuses) and all(
        item == "PASS"
        for item in statuses
    )

    evidence = {
        "schemaVersion": "volatiai-evidence-v108",
        "sourceDigest": source["sourceDigest"],
        "checks": checks,
        "approved": approved,
    }

    evidence_id, location = persist_cas(evidence)

    return {
        "schemaVersion": "volatiai-report-v108",
        "approved": approved,
        "status": (
            "PASS" if approved
            else "FAIL" if "FAIL" in statuses
            else "BLOCKED"
        ),
        "sourceDigest": source["sourceDigest"],
        "evidenceDigest": evidence_id,
        "evidencePath": str(
            location.relative_to(ROOT)
        ),
        "evidenceVerified": verify_cas(evidence_id),
        "checks": checks,
        "summary": {
            "passed": statuses.count("PASS"),
            "failed": statuses.count("FAIL"),
            "blocked": statuses.count("BLOCKED"),
        },
        "deploymentVerified": False,
        "runtimeIdentityVerified": False,
    }

def main():
    report = build_report()

    print(json.dumps(report, indent=2))

    return 0 if report["approved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
