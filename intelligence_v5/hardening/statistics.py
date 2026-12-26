import math

from intelligence_v5.integration.evidence import pearson


def verify_pearson_claim(claim):
    observations = claim.get("observations", {})

    x = observations.get("x")
    y = observations.get("y")

    if x is None or y is None:
        return {
            "verified": False,
            "reason": "missing_observations",
        }

    try:
        actual = pearson(x, y)
        reported = float(claim["reported_r"])

        if not math.isfinite(reported):
            raise ValueError("Nonfinite statistic")

        return {
            "verified": math.isclose(
                actual,
                reported,
                rel_tol=1e-10,
                abs_tol=1e-10,
            ),
            "computed": actual,
            "reported": reported,
        }

    except (ValueError, TypeError, KeyError) as exc:
        return {
            "verified": False,
            "reason": str(exc),
        }


def verify_v4_method(claim):
    method = claim.get("method", claim.get("algorithm"))

    if method in ("pearson", "pearson-r-v1"):
        return verify_pearson_claim(claim)

    return {
        "verified": False,
        "reason": "unsupported_method",
        "method": method,
    }
