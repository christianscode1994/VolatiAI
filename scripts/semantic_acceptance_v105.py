#!/usr/bin/env python3
"""VolatiAI v10.5 semantic acceptance verification."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCEPTANCE = ROOT / ".volatiai-acceptance"

def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def check(name, status, detail):
    return {
        "name": name,
        "status": status,
        "detail": detail,
    }

def evaluate(
    active,
    categories,
    licenses,
    units,
    coverage,
    resources,
    baseline,
    conformance,
):
    checks = []

    if not isinstance(active, list) or not all(
        isinstance(x, str) and x
        for x in active
    ):
        checks.append(check(
            "active_inventory",
            "BLOCKED",
            "Invalid active inventory",
        ))
        active_set = set()
    else:
        active_set = set(active)

        checks.append(check(
            "active_inventory",
            "PASS" if len(active_set) == len(active)
            else "FAIL",
            {
                "count": len(active),
                "unique": len(active_set),
            },
        ))

    if not isinstance(categories, dict):
        categories = {}

        checks.append(check(
            "category_registry",
            "BLOCKED",
            "Category registry unavailable",
        ))

    if not isinstance(licenses, dict):
        licenses = {}

        checks.append(check(
            "license_registry",
            "BLOCKED",
            "License registry unavailable",
        ))

    missing = sorted(active_set - set(licenses))

    category_candidates = sorted(
        set(missing) & set(categories)
    )

    missing_collectors = sorted(
        set(missing) - set(categories)
    )

    checks.append(check(
        "collector_license_coverage",
        "FAIL" if missing_collectors
        else "PASS",
        {
            "missingCollectors": missing_collectors,
            "categoryCandidates": category_candidates,
        },
    ))

    if category_candidates:
        checks.append(check(
            "category_producer_classification",
            "BLOCKED",
            {
                "reason": (
                    "Category membership does not prove "
                    "absence of source-producing behavior"
                ),
                "unresolved": category_candidates,
            },
        ))
    else:
        checks.append(check(
            "category_producer_classification",
            "PASS",
            "No unlicensed category candidates",
        ))

    if isinstance(units, dict):
        meta = units.get("_meta", {})
        declarations = units.get("sectors", {})

        if not isinstance(declarations, dict):
            checks.append(check(
                "unit_declarations",
                "BLOCKED",
                "Invalid unit declarations",
            ))
        else:
            declared = active_set & set(declarations)

            checks.append(check(
                "unit_declarations",
                "PASS",
                {
                    "declaredActive": len(declared),
                    "activeTotal": len(active_set),
                    "policy": meta.get("policy")
                    if isinstance(meta, dict)
                    else None,
                    "note": (
                        "Unit declaration coverage is "
                        "not observation-contract coverage"
                    ),
                },
            ))
    else:
        checks.append(check(
            "unit_declarations",
            "BLOCKED",
            "Unit schema unavailable",
        ))

    if isinstance(coverage, dict):
        historical = coverage.get(
            "active_sector_count"
        )

        checks.append(check(
            "sector_inventory_reconciliation",
            "PASS" if (
                type(historical) is int
                and historical == len(active_set)
                and active_set
            ) else "FAIL",
            {
                "current": len(active_set),
                "historical": historical,
            },
        ))
    else:
        checks.append(check(
            "sector_inventory_reconciliation",
            "BLOCKED",
            "Historical coverage unavailable",
        ))

    if not isinstance(resources, dict):
        checks.append(check(
            "resource_measurements",
            "BLOCKED",
            "Resource evidence unavailable",
        ))
    elif resources.get("failures"):
        checks.append(check(
            "resource_measurements",
            "FAIL",
            resources["failures"],
        ))
    elif not isinstance(
        resources.get("measurements"),
        (dict, list),
    ):
        checks.append(check(
            "resource_measurements",
            "BLOCKED",
            "Measurements missing",
        ))
    elif not resources["measurements"]:
        checks.append(check(
            "resource_measurements",
            "BLOCKED",
            "Measurements empty",
        ))
    elif not isinstance(baseline, dict):
        checks.append(check(
            "resource_measurements",
            "BLOCKED",
            "Baseline unavailable",
        ))
    elif not all(
        resources.get(key) is True
        for key in [
            "baseline_approved",
            "baseline_measurements_present",
            "baseline_source_present",
            "candidate_resource_measurements_integrated",
        ]
    ):
        checks.append(check(
            "resource_measurements",
            "BLOCKED",
            "Resource approval prerequisites missing",
        ))
    else:
        checks.append(check(
            "resource_measurements",
            "BLOCKED",
            "Measurement provenance and comparability "
            "not independently verified",
        ))

    if not isinstance(conformance, dict):
        checks.append(check(
            "observation_conformance",
            "BLOCKED",
            "Conformance evidence unavailable",
        ))
    elif (
        conformance.get("approved") is True
        and conformance.get("failures") == []
        and conformance.get("unresolved") == []
    ):
        checks.append(check(
            "observation_conformance",
            "BLOCKED",
            "Historical conformance is positive, "
            "but current observation contracts "
            "were not independently rerun",
        ))
    else:
        checks.append(check(
            "observation_conformance",
            "FAIL",
            "Existing conformance not approved",
        ))

    statuses = [
        item["status"] for item in checks
    ]

    approved = (
        bool(statuses)
        and all(x == "PASS" for x in statuses)
    )

    evidence = {
        "active": sorted(active_set),
        "checks": checks,
    }

    return {
        "schemaVersion": "volatiai-semantic-v105",
        "approved": approved,
        "status": (
            "PASS" if approved
            else "FAIL" if "FAIL" in statuses
            else "BLOCKED"
        ),
        "evidenceDigest": digest(evidence),
        "checks": checks,
        "summary": {
            "passed": statuses.count("PASS"),
            "failed": statuses.count("FAIL"),
            "blocked": statuses.count("BLOCKED"),
        },
    }

def build_report():
    paths = {
        "active": ROOT / "config/active_sectors.json",
        "categories": ROOT / "config/sectors.json",
        "licenses": ROOT / "config/source_licenses.json",
        "units": ROOT / "config/unit_schemas.json",
        "coverage": ACCEPTANCE / "sector_coverage.json",
        "resources": ACCEPTANCE /
                     "resource_measurements_integrated.json",
        "baseline": ACCEPTANCE / "resource_baseline.json",
        "conformance": ACCEPTANCE /
                       "real_data_conformance.json",
    }

    data = {
        key: read_json(path)
        for key, path in paths.items()
    }

    report = evaluate(**data)

    report["inputDigests"] = {
        key: digest(value)
        for key, value in data.items()
        if value is not None
    }

    return report

def main():
    report = build_report()

    print(json.dumps(report, indent=2))

    return 0 if report["approved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
