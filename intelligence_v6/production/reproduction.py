import math
import statistics


def independent_pearson(x, y):
    if len(x) != len(y) or len(x) < 4:
        raise ValueError("Invalid observation lengths")

    if any(
        isinstance(v, bool)
        or not isinstance(v, (int, float))
        or not math.isfinite(v)
        for v in x + y
    ):
        raise ValueError("Invalid observation")

    mx = statistics.fmean(x)
    my = statistics.fmean(y)

    covariance = sum(
        (a - mx) * (b - my)
        for a, b in zip(x, y)
    )

    sx = sum((a - mx) ** 2 for a in x)
    sy = sum((b - my) ** 2 for b in y)

    if sx == 0 or sy == 0:
        raise ValueError("Constant observations")

    return covariance / math.sqrt(sx * sy)


def reproduce_claim(claim):
    method = claim.get("algorithm")

    if method != "pearson-r-v1":
        return {
            "status": "unsupported",
            "method": method,
        }

    observations = claim.get("observations", {})

    try:
        actual = independent_pearson(
            observations["x"],
            observations["y"],
        )

        reported = claim["reported_r"]

        valid = (
            isinstance(reported, (int, float))
            and not isinstance(reported, bool)
            and math.isfinite(reported)
            and math.isclose(
                actual,
                reported,
                rel_tol=1e-10,
                abs_tol=1e-10,
            )
        )

        return {
            "status": (
                "reproduced"
                if valid
                else "failed"
            ),
            "computed_r": actual,
            "reported_r": reported,
        }

    except (KeyError, TypeError, ValueError) as exc:
        return {
            "status": "failed",
            "reason": str(exc),
        }
