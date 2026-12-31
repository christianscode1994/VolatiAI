#!/usr/bin/env python3
"""VolatiAI v10.7 evidence closure verification."""

import hashlib
import json
import statistics
from pathlib import Path

from semantic_acceptance_v105 import build_report as semantic_report
from runtime_evidence_v106 import (
    build_report as runtime_report,
    measure_candidate,
)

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

def load(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None

def check(name, status, detail):
    return {
        "name": name,
        "status": status,
        "detail": detail,
    }

def repeated_measurements(repetitions=3):
    runs = [
        measure_candidate()
        for _ in range(repetitions)
    ]

    if not all(run["allPassed"] for run in runs):
        return check(
            "resource_repetitions",
            "FAIL",
            "One or more measurement suites failed",
        )

    first = runs[0]["measurements"]

    summary = []

    for index, measurement in enumerate(first):
        samples = [
            run["measurements"][index]["wallSeconds"]
            for run in runs
        ]

        summary.append({
            "command": measurement["command"],
            "samples": samples,
            "medianSeconds": statistics.median(samples),
            "minSeconds": min(samples),
            "maxSeconds": max(samples),
            "scope": "local-subprocess",
        })

    return check(
        "resource_repetitions",
        "PASS",
        {
            "repetitions": repetitions,
            "summary": summary,
            "baselineApproved": False,
        },
    )

def verify_current_coverage():
    active = load(
        ROOT / "config/active_sectors.json"
    )

    if not isinstance(active, list):
        return check(
            "current_sector_coverage",
            "BLOCKED",
            "Active sector inventory unavailable",
        )

    if not all(
        isinstance(item, str) and item
        for item in active
    ):
        return check(
            "current_sector_coverage",
            "FAIL",
            "Invalid sector identifiers",
        )

    if len(active) != len(set(active)):
        return check(
            "current_sector_coverage",
            "FAIL",
            "Duplicate active sectors",
        )

    historical = load(
        ACCEPTANCE / "sector_coverage.json"
    )

    previous = (
        historical.get("active_sector_count")
        if isinstance(historical, dict)
        else None
    )

    return check(
        "current_sector_coverage",
        "PASS",
        {
            "currentCount": len(active),
            "historicalCount": previous,
            "historicalDrift": (
                previous - len(active)
                if type(previous) is int
                else None
            ),
            "inventoryDigest": digest(sorted(active)),
            "note": (
                "Current inventory verified; "
                "historical coverage remains separate"
            ),
        },
    )

def verify_producer_routes():
    active = load(
        ROOT / "config/active_sectors.json"
    )

    categories = load(
        ROOT / "config/sectors.json"
    )

    licenses = load(
        ROOT / "config/source_licenses.json"
    )

    if not (
        isinstance(active, list)
        and isinstance(categories, dict)
        and isinstance(licenses, dict)
    ):
        return check(
            "producer_routes",
            "BLOCKED",
            "Required registries unavailable",
        )

    unresolved = sorted(
        set(active) & set(categories) - set(licenses)
    )

    if not unresolved:
        return check(
            "producer_routes",
            "PASS",
            "No unlicensed category identifiers",
        )

    references = {}

    for category in unresolved:
        files = []

        for worker in (ROOT / "workers").glob(
            "sector-*/src/index.js"
        ):
            text = worker.read_text(
                encoding="utf-8"
            )

            if category in text:
                files.append(
                    str(worker.relative_to(ROOT))
                )

        references[category] = files

    return check(
        "producer_routes",
        "BLOCKED",
        {
            "unresolved": unresolved,
            "references": references,
            "reason": (
                "Runtime producer authorization "
                "and KV write behavior not verified"
            ),
        },
    )

def verify_observation_contracts():
    schemas = load(
        ROOT / "config/unit_schemas.json"
    )

    if not isinstance(schemas, dict):
        return check(
            "observation_contracts",
            "BLOCKED",
            "Unit schemas unavailable",
        )

    declarations = schemas.get("sectors", {})

    if not isinstance(declarations, dict):
        return check(
            "observation_contracts",
            "BLOCKED",
            "Invalid unit schema structure",
        )

    candidates = {}

    for sector, declaration in declarations.items():
        if not isinstance(declaration, dict):
            continue

        candidates[sector] = {
            "unit": declaration.get("unit"),
            "dimension": declaration.get("dimension"),
            "direction": declaration.get("direction"),
        }

    return check(
        "observation_contracts",
        "BLOCKED",
        {
            "candidateDeclarations": candidates,
            "reason": (
                "Unit declarations do not establish "
                "observation value types, freshness, "
                "or actual Worker response behavior"
            ),
        },
    )

def build_report():
    semantic = semantic_report()
    runtime = runtime_report()

    checks = [
        repeated_measurements(),
        verify_current_coverage(),
        verify_producer_routes(),
        verify_observation_contracts(),
    ]

    statuses = [x["status"] for x in checks]

    approved = (
        semantic["approved"]
        and runtime["approved"]
        and all(x == "PASS" for x in statuses)
    )

    evidence = {
        "semanticDigest": semantic["evidenceDigest"],
        "runtimeDigest": runtime["evidenceDigest"],
        "checks": checks,
    }

    return {
        "schemaVersion": "volatiai-evidence-v107",
        "approved": bool(approved),
        "status": (
            "PASS" if approved
            else "FAIL" if (
                semantic["status"] == "FAIL"
                or runtime["status"] == "FAIL"
                or "FAIL" in statuses
            )
            else "BLOCKED"
        ),
        "evidenceDigest": digest(evidence),
        "semantic": {
            "status": semantic["status"],
            "evidenceDigest": semantic["evidenceDigest"],
        },
        "runtime": {
            "status": runtime["status"],
            "evidenceDigest": runtime["evidenceDigest"],
        },
        "checks": checks,
        "releaseApproved": False,
    }

def main():
    report = build_report()
    print(json.dumps(report, indent=2))
    return 0 if report["approved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
