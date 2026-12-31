from intelligence_core.contracts import (
    canonical_hash,
)

from .connectors import (
    normalize_connector_record,
    restore_connector_record,
)


def verify_roundtrip(contract, record):
    envelope = normalize_connector_record(
        contract,
        record,
    )

    restored = restore_connector_record(
        envelope
    )

    return {
        "passed": restored == record,
        "input_hash": canonical_hash(record),
        "output_hash":
            canonical_hash(restored),
    }


def release_decision(results):
    failures = [
        name
        for name, result in results.items()
        if not result.get("passed", False)
    ]

    return {
        "approved": not failures,
        "failures": failures,
        "checks": sorted(results),
    }
