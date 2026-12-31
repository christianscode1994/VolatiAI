#!/usr/bin/env python3
"""VolatiAI v10.2 fail-closed evidence reconciliation."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCEPTANCE = ROOT / ".volatiai-acceptance"

EVIDENCE_FILES = {
    "decision": ACCEPTANCE / "decision.json",
    "coverage": ACCEPTANCE / "sector_coverage.json",
    "conformance": ACCEPTANCE / "real_data_conformance.json",
    "resources": ACCEPTANCE / "resource_measurements_integrated.json",
    "licenses": ACCEPTANCE / "license_reconciliation.json",
    "inventory": ACCEPTANCE / "schema_inventory.json",
    "active": ROOT / "config/active_sectors.json",
    "units": ROOT / "config/unit_schemas.json",
}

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

def load_evidence():
    loaded = {}
    errors = {}

    for name, path in EVIDENCE_FILES.items():
        try:
            loaded[name] = json.loads(
                path.read_text(encoding="utf-8")
            )
        except Exception as exc:
            errors[name] = type(exc).__name__
            loaded[name] = None

    return loaded, errors

def evaluate(data, errors):
    checks = []

    def add(name, status, detail):
        checks.append({
            "name": name,
            "status": status,
            "detail": detail,
        })

    for name in EVIDENCE_FILES:
        if name in errors:
            add(
                f"evidence_{name}",
                "BLOCKED",
                f"Missing or unreadable: {errors[name]}",
            )

    active = data.get("active")

    if not isinstance(active, list):
        add(
            "active_inventory",
            "BLOCKED",
            "Active sector inventory unavailable",
        )
        active_set = set()
    elif any(
        not isinstance(item, str) or not item
        for item in active
    ):
        add(
            "active_inventory",
            "FAIL",
            "Invalid sector identifiers",
        )
        active_set = set()
    else:
        active_set = set(active)

        if len(active_set) != len(active):
            add(
                "active_inventory",
                "FAIL",
                "Duplicate active sectors",
            )
        else:
            add(
                "active_inventory",
                "PASS",
                f"{len(active_set)} unique active sectors",
            )

    coverage = data.get("coverage")

    if isinstance(coverage, dict) and active_set:
        reported = coverage.get("active_sector_count")

        if type(reported) is not int:
            add(
                "sector_count",
                "BLOCKED",
                "Coverage count missing",
            )
        elif reported != len(active_set):
            add(
                "sector_count",
                "FAIL",
                f"Current={len(active_set)}, "
                f"reported={reported}",
            )
        else:
            add(
                "sector_count",
                "PASS",
                "Sector counts agree",
            )

        if coverage.get("approved") is not True:
            add(
                "sector_coverage_approval",
                "FAIL",
                "Existing coverage not approved",
            )
        else:
            add(
                "sector_coverage_approval",
                "PASS",
                "Existing coverage approved",
            )
    else:
        add(
            "sector_count",
            "BLOCKED",
            "Coverage comparison unavailable",
        )

    licenses = data.get("licenses")

    if isinstance(licenses, dict):
        missing = licenses.get("missing_sector_count")

        if type(missing) is not int:
            add(
                "license_count",
                "BLOCKED",
                "Missing license count unavailable",
            )
        elif missing != 0:
            add(
                "license_count",
                "FAIL",
                f"{missing} sectors lack license evidence",
            )
        else:
            add(
                "license_count",
                "PASS",
                "No missing sectors reported",
            )

        add(
            "license_approval",
            "PASS" if licenses.get("approved") is True
            else "FAIL",
            "License reconciliation approval status",
        )
    else:
        add(
            "license_count",
            "BLOCKED",
            "License reconciliation unavailable",
        )

    units = data.get("units")

    if isinstance(units, dict):
        sector_schemas = units.get("sectors")

        if isinstance(sector_schemas, dict):
            missing = sorted(
                active_set - set(sector_schemas)
            )

            add(
                "direct_schema_coverage",
                "PASS" if not missing and active_set
                else "BLOCKED",
                {
                    "schema_entries": len(sector_schemas),
                    "unmatched_active": len(missing),
                    "examples": missing[:15],
                    "note": (
                        "Direct key matching only; "
                        "shared schema applicability "
                        "not yet verified"
                    ),
                },
            )
        else:
            add(
                "direct_schema_coverage",
                "BLOCKED",
                "Unit schema registry unavailable",
            )
    else:
        add(
            "direct_schema_coverage",
            "BLOCKED",
            "Unit schemas unavailable",
        )

    conformance = data.get("conformance")

    if isinstance(conformance, dict):
        failures = conformance.get("failures")
        unresolved = conformance.get("unresolved")

        valid_lists = (
            isinstance(failures, list)
            and isinstance(unresolved, list)
        )

        if not valid_lists:
            add(
                "real_data_conformance",
                "BLOCKED",
                "Conformance evidence incomplete",
            )
        elif failures or unresolved:
            add(
                "real_data_conformance",
                "FAIL",
                "Unresolved conformance failures",
            )
        elif conformance.get("approved") is True:
            add(
                "real_data_conformance",
                "PASS",
                "Existing conformance approved",
            )
        else:
            add(
                "real_data_conformance",
                "FAIL",
                "Conformance not approved",
            )
    else:
        add(
            "real_data_conformance",
            "BLOCKED",
            "Conformance unavailable",
        )

    resources = data.get("resources")

    if isinstance(resources, dict):
        required = [
            "baseline_approved",
            "baseline_measurements_present",
            "baseline_source_present",
            "candidate_resource_measurements_integrated",
        ]

        failures = resources.get("failures")

        if not isinstance(failures, list):
            add(
                "resource_baseline",
                "BLOCKED",
                "Resource failure list unavailable",
            )
        elif failures:
            add(
                "resource_baseline",
                "FAIL",
                failures,
            )
        elif all(
            resources.get(key) is True
            for key in required
        ):
            add(
                "resource_baseline",
                "PASS",
                "Required resource flags verified "
                "by existing evidence",
            )
        else:
            add(
                "resource_baseline",
                "BLOCKED",
                "Resource baseline evidence incomplete",
            )
    else:
        add(
            "resource_baseline",
            "BLOCKED",
            "Resource evidence unavailable",
        )

    decision = data.get("decision")

    if isinstance(decision, dict):
        failures = decision.get("failures")
        existing_checks = decision.get("checks")

        if not isinstance(failures, list) or not isinstance(
            existing_checks, list
        ):
            add(
                "existing_decision",
                "BLOCKED",
                "Decision structure incomplete",
            )
        elif failures:
            add(
                "existing_decision",
                "FAIL",
                failures,
            )
        elif not existing_checks:
            add(
                "existing_decision",
                "BLOCKED",
                "No existing checks recorded",
            )
        elif any(
            not isinstance(item, dict)
            or item.get("passed") is not True
            or item.get("exit_code") != 0
            for item in existing_checks
        ):
            add(
                "existing_decision",
                "FAIL",
                "Existing check failure",
            )
        elif decision.get("approved") is True:
            add(
                "existing_decision",
                "PASS",
                "Existing local decision approved",
            )
        else:
            add(
                "existing_decision",
                "FAIL",
                "Existing local decision rejected",
            )
    else:
        add(
            "existing_decision",
            "BLOCKED",
            "Existing decision unavailable",
        )

    inventory = data.get("inventory")

    if isinstance(inventory, dict):
        failures = inventory.get("failures")

        if not isinstance(failures, list):
            add(
                "schema_inventory",
                "BLOCKED",
                "Inventory failures unavailable",
            )
        elif failures:
            add(
                "schema_inventory",
                "FAIL",
                failures,
            )
        else:
            add(
                "schema_inventory",
                "PASS",
                "No schema inventory failures reported",
            )
    else:
        add(
            "schema_inventory",
            "BLOCKED",
            "Schema inventory unavailable",
        )

    statuses = [item["status"] for item in checks]

    approved = bool(statuses) and all(
        status == "PASS" for status in statuses
    )

    evidence_hashes = {}

    for name, value in data.items():
        if value is not None:
            evidence_hashes[name] = digest(value)

    evidence_digest = digest(evidence_hashes)

    return {
        "schemaVersion": "volatiai-reconciliation-v102",
        "approved": approved,
        "status": (
            "PASS" if approved
            else "FAIL" if "FAIL" in statuses
            else "BLOCKED"
        ),
        "activeSectorCount": len(active_set),
        "evidenceDigest": evidence_digest,
        "evidenceHashes": evidence_hashes,
        "checks": checks,
        "summary": {
            "passed": statuses.count("PASS"),
            "failed": statuses.count("FAIL"),
            "blocked": statuses.count("BLOCKED"),
        },
        "cryptographicApprovalVerified": False,
        "deploymentVerified": False,
        "runtimeVerified": False,
    }

def main():
    data, errors = load_evidence()
    result = evaluate(data, errors)

    print(json.dumps(result, indent=2))

    raise SystemExit(0 if result["approved"] else 2)

if __name__ == "__main__":
    main()
