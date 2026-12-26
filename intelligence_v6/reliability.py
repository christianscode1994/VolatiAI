def assess_source(metadata):
    checks = {
        "available": metadata.get("available") is True,
        "complete": metadata.get("complete") is True,
        "method_documented":
            metadata.get("method_documented") is True,
        "revision_checked":
            metadata.get("revision_checked") is True,
        "corroborated":
            metadata.get("corroborated") is True,
    }

    return {
        "checks": checks,
        "passed": sum(checks.values()),
        "total": len(checks),
        "fully_documented": all(checks.values()),
        "note": (
            "Diagnostic checklist, not a calibrated "
            "probability of source truth"
        ),
    }
