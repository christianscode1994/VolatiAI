from intelligence_v5.hardening.statistics import (
    verify_v4_method,
)


def verify_statistics(claim):
    result = verify_v4_method(claim)

    if result.get("verified"):
        return {
            "status": "reproduced",
            "details": result,
        }

    return {
        "status": "unsupported"
        if result.get("reason") == "unsupported_method"
        else "failed",
        "details": result,
    }
