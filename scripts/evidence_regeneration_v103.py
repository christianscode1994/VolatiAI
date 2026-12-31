#!/usr/bin/env python3
"""VolatiAI v10.3 evidence regeneration and verification."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCEPTANCE = ROOT / ".volatiai-acceptance"

sys.path.insert(0, str(ROOT / "scripts"))

from evidence_reconciliation_v102 import (
    load_evidence,
    evaluate,
)

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None

def inspect_sectors():
    active = read_json(
        ROOT / "config/active_sectors.json"
    )

    coverage = read_json(
        ACCEPTANCE / "sector_coverage.json"
    )

    if not isinstance(active, list):
        return {
            "status": "BLOCKED",
            "reason": "Active inventory unavailable",
        }

    if not all(
        isinstance(item, str) and item
        for item in active
    ):
        return {
            "status": "FAIL",
            "reason": "Invalid sector identifiers",
        }

    unique = set(active)

    if len(unique) != len(active):
        return {
            "status": "FAIL",
            "reason": "Duplicate sector identifiers",
        }

    historical = (
        coverage.get("active_sector_count")
        if isinstance(coverage, dict)
        else None
    )

    return {
        "status": (
            "PASS" if historical == len(unique)
            else "FAIL"
        ),
        "currentCount": len(unique),
        "historicalCount": historical,
        "difference": (
            historical - len(unique)
            if type(historical) is int
            else None
        ),
        "inventoryDigest": digest(sorted(unique)),
    }

def inspect_licenses():
    active = read_json(
        ROOT / "config/active_sectors.json"
    )

    licenses = read_json(
        ROOT / "config/source_licenses.json"
    )

    if not isinstance(active, list):
        return {
            "status": "BLOCKED",
            "reason": "Active sectors unavailable",
        }

    if licenses is None:
        return {
            "status": "BLOCKED",
            "reason": "License source unavailable",
        }

    if isinstance(licenses, dict):
        entries = licenses.get("sectors", licenses)
    else:
        entries = licenses

    if not isinstance(entries, (dict, list)):
        return {
            "status": "BLOCKED",
            "reason": "Unknown license structure",
        }

    if isinstance(entries, dict):
        known = set(entries)
    else:
        known = {
            item.get("sector")
            for item in entries
            if isinstance(item, dict)
            and isinstance(item.get("sector"), str)
        }

    missing = sorted(set(active) - known)

    return {
        "status": "PASS" if not missing else "FAIL",
        "activeCount": len(set(active)),
        "licenseEntryCount": len(known),
        "missingCount": len(missing),
        "missing": missing,
        "note": (
            "Presence-only reconciliation; "
            "license authenticity and legal "
            "applicability are not established"
        ),
    }

def inspect_schemas():
    active = read_json(
        ROOT / "config/active_sectors.json"
    )

    units = read_json(
        ROOT / "config/unit_schemas.json"
    )

    if not isinstance(active, list):
        return {
            "status": "BLOCKED",
            "reason": "Active inventory unavailable",
        }

    if not isinstance(units, dict):
        return {
            "status": "BLOCKED",
            "reason": "Unit schemas unavailable",
        }

    schemas = units.get("sectors")

    if not isinstance(schemas, dict):
        return {
            "status": "BLOCKED",
            "reason": "Invalid unit schema structure",
        }

    direct = set(active) & set(schemas)
    unmatched = sorted(set(active) - set(schemas))

    return {
        "status": (
            "PASS" if not unmatched
            else "BLOCKED"
        ),
        "directMatches": len(direct),
        "schemaEntries": len(schemas),
        "unmatchedCount": len(unmatched),
        "examples": unmatched[:20],
        "note": (
            "Shared/group schema applicability "
            "requires explicit mapping"
        ),
    }

def inspect_resources():
    baseline = read_json(
        ACCEPTANCE / "resource_baseline.json"
    )

    integrated = read_json(
        ACCEPTANCE /
        "resource_measurements_integrated.json"
    )

    if not isinstance(integrated, dict):
        return {
            "status": "BLOCKED",
            "reason": "Integrated measurements unavailable",
        }

    measurements = integrated.get("measurements")

    if not isinstance(measurements, (dict, list)):
        return {
            "status": "BLOCKED",
            "reason": "Measurement structure unavailable",
        }

    failures = integrated.get("failures")

    if not isinstance(failures, list):
        return {
            "status": "BLOCKED",
            "reason": "Failure evidence unavailable",
        }

    if failures:
        status = "FAIL"
    elif all(
        integrated.get(field) is True
        for field in [
            "baseline_approved",
            "baseline_measurements_present",
            "baseline_source_present",
            "candidate_resource_measurements_integrated",
        ]
    ) and baseline is not None:
        status = "BLOCKED"
    else:
        status = "BLOCKED"

    return {
        "status": status,
        "baselinePresent": baseline is not None,
        "measurementDigest": digest(measurements),
        "failures": failures,
        "note": (
            "Independent resource measurement "
            "provenance not yet established"
        ),
    }

def build_report():
    data, errors = load_evidence()

    previous = evaluate(data, errors)

    checks = {
        "sectorInventory": inspect_sectors(),
        "licenses": inspect_licenses(),
        "schemas": inspect_schemas(),
        "resources": inspect_resources(),
    }

    statuses = [
        item["status"]
        for item in checks.values()
    ]

    approved = (
        previous["approved"]
        and statuses
        and all(
            status == "PASS"
            for status in statuses
        )
    )

    evidence = {
        "previousEvidenceDigest":
            previous["evidenceDigest"],
        "checks": checks,
    }

    return {
        "schemaVersion": "volatiai-evidence-v103",
        "approved": bool(approved),
        "status": (
            "PASS" if approved
            else "FAIL" if "FAIL" in statuses
            or previous["status"] == "FAIL"
            else "BLOCKED"
        ),
        "evidenceDigest": digest(evidence),
        "evidence": evidence,
        "cryptographicApprovalVerified": False,
        "deploymentVerified": False,
        "runtimeVerified": False,
    }

def main():
    report = build_report()

    print(json.dumps(report, indent=2))

    return 0 if report["approved"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
