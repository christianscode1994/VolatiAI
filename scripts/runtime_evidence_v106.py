#!/usr/bin/env python3
"""VolatiAI v10.6 bounded runtime evidence verification."""

import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCEPTANCE = ROOT / ".volatiai-acceptance"

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

VOLATILE_KEYS = {
    "wallSeconds",
    "childUserCpuSeconds",
    "childSystemCpuSeconds",
    "candidateSeconds",
    "baselineSeconds",
    "ratio",
}

def strip_volatile(value):
    if isinstance(value, dict):
        return {k: strip_volatile(v) for k, v in value.items() if k not in VOLATILE_KEYS}
    if isinstance(value, list):
        return [strip_volatile(v) for v in value]
    return value

def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None

def result(name, status, detail):
    return {
        "name": name,
        "status": status,
        "detail": detail,
    }

def measure_command(command, timeout=30):
    """Measure a bounded subprocess without external requests."""

    start = time.monotonic()

    before = resource.getrusage(resource.RUSAGE_CHILDREN)

    try:
        completed = subprocess.run(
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

        exit_code = completed.returncode
        timed_out = False

    except subprocess.TimeoutExpired:
        exit_code = None
        timed_out = True

    after = resource.getrusage(resource.RUSAGE_CHILDREN)

    elapsed = time.monotonic() - start

    return {
        "command": command,
        "exitCode": exit_code,
        "timedOut": timed_out,
        "wallSeconds": round(elapsed, 6),
        "childUserCpuSeconds": round(
            after.ru_utime - before.ru_utime, 6
        ),
        "childSystemCpuSeconds": round(
            after.ru_stime - before.ru_stime, 6
        ),
        "measurementScope": "local-subprocess",
        "productionKVWritesMeasured": False,
    }

def measure_candidate():
    commands = [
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

    measurements = []

    for command in commands:
        measurements.append(
            measure_command(command, timeout=60)
        )

    return {
        "schemaVersion": "volatiai-resource-candidate-v106",
        "measurements": measurements,
        "allPassed": all(
            item["exitCode"] == 0
            and not item["timedOut"]
            for item in measurements
        ),
    }

def compare_baseline(candidate, baseline):
    if not isinstance(baseline, dict):
        return result(
            "baseline_comparison",
            "BLOCKED",
            "Baseline unavailable",
        )

    if baseline.get("approved") is not True:
        return result(
            "baseline_comparison",
            "BLOCKED",
            "Baseline not approved",
        )

    existing = baseline.get("measurements")

    if not isinstance(existing, list) or not existing:
        return result(
            "baseline_comparison",
            "BLOCKED",
            "Comparable baseline measurements missing",
        )

    current = candidate["measurements"]

    if len(existing) != len(current):
        return result(
            "baseline_comparison",
            "BLOCKED",
            "Measurement suite mismatch",
        )

    comparisons = []

    for old, new in zip(existing, current):
        if old.get("command") != new.get("command"):
            return result(
                "baseline_comparison",
                "BLOCKED",
                "Command mismatch",
            )

        old_time = old.get("wallSeconds")
        new_time = new.get("wallSeconds")

        if not isinstance(old_time, (int, float)) or old_time <= 0:
            return result(
                "baseline_comparison",
                "BLOCKED",
                "Invalid baseline timing",
            )

        if not isinstance(new_time, (int, float)) or new_time < 0:
            return result(
                "baseline_comparison",
                "FAIL",
                "Invalid candidate timing",
            )

        ratio = new_time / old_time

        comparisons.append({
            "command": new["command"],
            "baselineSeconds": old_time,
            "candidateSeconds": new_time,
            "ratio": ratio,
            "threshold": float(os.environ.get("VOLATIAI_BASELINE_MAX_RATIO", "1.5")),
        })

    passed = all(
        item["ratio"] <= item["threshold"]
        for item in comparisons
    )

    return result(
        "baseline_comparison",
        "PASS" if passed else "FAIL",
        comparisons,
    )

def verify_sector_inventory():
    active = read_json(
        ROOT / "config/active_sectors.json"
    )

    if not isinstance(active, list):
        return result(
            "sector_inventory",
            "BLOCKED",
            "Active sector inventory unavailable",
        )

    if not all(
        isinstance(item, str) and item
        for item in active
    ):
        return result(
            "sector_inventory",
            "FAIL",
            "Invalid sector identifiers",
        )

    unique = set(active)

    if len(unique) != len(active):
        return result(
            "sector_inventory",
            "FAIL",
            "Duplicate active sectors",
        )

    historical = read_json(
        ACCEPTANCE / "sector_coverage.json"
    )

    reported = (
        historical.get("active_sector_count")
        if isinstance(historical, dict)
        else None
    )

    return result(
        "sector_inventory",
        "PASS" if reported == len(unique)
        else "FAIL",
        {
            "current": len(unique),
            "historical": reported,
            "inventoryDigest": digest(sorted(unique)),
        },
    )

def verify_categories():
    active = read_json(
        ROOT / "config/active_sectors.json"
    )

    categories = read_json(
        ROOT / "config/sectors.json"
    )

    licenses = read_json(
        ROOT / "config/source_licenses.json"
    )

    if not (
        isinstance(active, list)
        and isinstance(categories, dict)
        and isinstance(licenses, dict)
    ):
        return result(
            "category_producers",
            "BLOCKED",
            "Required configuration unavailable",
        )

    unresolved = sorted(
        set(active)
        & set(categories)
        - set(licenses)
    )

    if not unresolved:
        return result(
            "category_producers",
            "PASS",
            "No unlicensed category identifiers",
        )

    evidence = {}

    worker_root = ROOT / "workers"

    worker_files = [
        p for p in worker_root.rglob("*")
        if p.is_file()
        and p.suffix in {".js", ".mjs"}
        and "node_modules" not in p.parts
        and ".wrangler" not in p.parts
    ]

    for category in unresolved:
        references = []

        for file in worker_files:
            try:
                text = file.read_text(
                    encoding="utf-8"
                )
            except UnicodeError:
                continue

            if category in text:
                references.append(
                    str(file.relative_to(ROOT))
                )

        evidence[category] = {
            "sourceReferences": references[:20],
            "producerBehaviorVerified": False,
        }

    return result(
        "category_producers",
        "BLOCKED",
        {
            "unresolved": unresolved,
            "evidence": evidence,
            "reason": (
                "Source references do not prove whether "
                "a category has an authorized producer route"
            ),
        },
    )

def verify_observation_contracts():
    contracts = read_json(
        ROOT / "config/sector_contracts.json"
    )

    fixtures = read_json(
        ROOT / "tests/sector_observations.json"
    )

    if not isinstance(contracts, dict):
        return result(
            "observation_contracts",
            "BLOCKED",
            "No executable sector contract registry",
        )

    if not isinstance(fixtures, list) or not fixtures:
        return result(
            "observation_contracts",
            "BLOCKED",
            "No controlled observation fixtures",
        )

    failures = []
    checked = 0

    for observation in fixtures:
        if not isinstance(observation, dict):
            failures.append("Invalid fixture")
            continue

        sector = observation.get("sector")
        contract = contracts.get(sector)

        if not isinstance(contract, dict):
            failures.append(
                f"Missing contract: {sector}"
            )
            continue

        value = observation.get("value")

        if contract.get("type") == "number":
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
            ):
                failures.append(
                    f"Invalid numeric value: {sector}"
                )
                continue

            minimum = contract.get("min")
            maximum = contract.get("max")

            if minimum is not None and value < minimum:
                failures.append(
                    f"Below minimum: {sector}"
                )

            if maximum is not None and value > maximum:
                failures.append(
                    f"Above maximum: {sector}"
                )

        elif contract.get("type") == "enum":
            if value not in contract.get("values", []):
                failures.append(
                    f"Invalid enum: {sector}"
                )

        else:
            failures.append(
                f"Unsupported contract: {sector}"
            )

        checked += 1

    return result(
        "observation_contracts",
        "FAIL" if failures else "BLOCKED",
        {
            "fixturesChecked": checked,
            "failures": failures,
            "reason": (
                "Fixture validation alone cannot establish "
                "current live Worker observation correctness"
            ),
        },
    )

def build_report():
    candidate = measure_candidate()

    baseline = read_json(
        ACCEPTANCE / "resource_baseline.json"
    )

    checks = [
        result(
            "candidate_measurements",
            "PASS" if candidate["allPassed"]
            else "FAIL",
            candidate["measurements"],
        ),
        compare_baseline(candidate, baseline),
        verify_sector_inventory(),
        verify_categories(),
        verify_observation_contracts(),
    ]

    statuses = [item["status"] for item in checks]

    approved = bool(statuses) and all(
        item == "PASS" for item in statuses
    )

    evidence = {
        "candidate": candidate,
        "checks": checks,
    }

    return {
        "schemaVersion": "volatiai-runtime-v106",
        "approved": approved,
        "status": (
            "PASS" if approved
            else "FAIL" if "FAIL" in statuses
            else "BLOCKED"
        ),
        "evidenceDigest": digest(strip_volatile(evidence)),
        "candidate": candidate,
        "checks": checks,
        "summary": {
            "passed": statuses.count("PASS"),
            "failed": statuses.count("FAIL"),
            "blocked": statuses.count("BLOCKED"),
        },
        "productionRuntimeVerified": False,
    }

def main():
    report = build_report()

    print(json.dumps(report, indent=2))

    return 0 if report["approved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
