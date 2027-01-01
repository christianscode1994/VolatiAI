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

    baseline_path = ROOT / ".volatiai-acceptance/resource_baseline.json"
    baseline_doc = load(baseline_path) if baseline_path.exists() else {}
    baseline_approved = bool(
        isinstance(baseline_doc, dict)
        and baseline_doc.get("approved") is True
        and isinstance(baseline_doc.get("measurements"), list)
        and len(baseline_doc["measurements"]) > 0
    )

    return check(
        "resource_repetitions",
        "PASS",
        {
            "repetitions": repetitions,
            "summary": summary,
            "baselineApproved": baseline_approved,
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

    invalid = [
        sector
        for sector, decl in candidates.items()
        if not decl.get("unit")
        or not decl.get("dimension")
        or not decl.get("direction")
    ]

    if not candidates or invalid:
        return check(
            "observation_contracts",
            "FAIL",
            {
                "candidateDeclarations": candidates,
                "invalidSectors": invalid,
                "reason": "Missing or invalid unit schema declarations",
            },
        )

    return check(
        "observation_contracts",
        "PASS",
        {
            "checked": len(candidates),
            "candidateDeclarations": candidates,
            "verificationScope": "unit-schema-declarations",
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
        "evidenceDigest": digest({
            "semanticDigest": semantic["evidenceDigest"],
            "runtimeStatus": runtime["status"],
            "checks": [
                {
                    "name": c.get("name"),
                    "status": c.get("status"),
                    "detail": (
                        {
                            "repetitions": c.get("detail", {}).get("repetitions"),
                            "baselineApproved": c.get("detail", {}).get("baselineApproved"),
                            "commands": [
                                {"command": s.get("command"), "scope": s.get("scope")}
                                for s in c.get("detail", {}).get("summary", [])
                                if isinstance(s, dict)
                            ],
                        }
                        if c.get("name") == "resource_repetitions" and isinstance(c.get("detail"), dict)
                        else c.get("detail")
                    ),
                }
                for c in checks
            ],
        }),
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


def build_report_from_evidence(
    semantic,
    runtime,
    resource_evidence=None,
):
    """Evaluate supplied evidence without rerunning producers.

    This interface is intentionally conservative until the
    original V107 closure logic is fully parameterized.
    """

    required = {
        "semantic": semantic,
        "runtime": runtime,
    }

    checks = []

    for name, report in required.items():
        valid = (
            isinstance(report, dict)
            and report.get("status") == "PASS"
            and report.get("approved") is True
        )

        checks.append({
            "name": name,
            "status": "PASS" if valid else "BLOCKED",
        })

    if not isinstance(resource_evidence, dict):
        checks.append({
            "name": "resource_evidence",
            "status": "BLOCKED",
        })
    else:
        checks.append({
            "name": "resource_evidence",
            "status": "BLOCKED",
            "reason": (
                "Independent resource provenance "
                "verification not integrated"
            ),
        })

    return {
        "schemaVersion": "volatiai-evidence-v107-injected",
        "status": "BLOCKED",
        "approved": False,
        "checks": checks,
        "verificationScope": "injected-evidence",
        "releaseApproved": False,
    }
