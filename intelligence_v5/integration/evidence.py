import hashlib
import json
import math
import statistics


ALGORITHM = "pearson-r-v1"


def canonical(obj):
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    ).encode("utf-8")


def digest(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()


def finite_series(values):
    if not isinstance(values, list):
        raise ValueError("Expected list")

    if len(values) < 4:
        raise ValueError("At least four observations required")

    if any(
        isinstance(x, bool)
        or not isinstance(x, (int, float))
        or not math.isfinite(x)
        for x in values
    ):
        raise ValueError("Invalid observations")

    return [float(x) for x in values]


def pearson(x, y):
    x = finite_series(x)
    y = finite_series(y)

    if len(x) != len(y):
        raise ValueError("Series lengths differ")

    mx = statistics.fmean(x)
    my = statistics.fmean(y)

    xx = sum((v - mx) ** 2 for v in x)
    yy = sum((v - my) ** 2 for v in y)

    if xx <= 0 or yy <= 0:
        raise ValueError("Constant series")

    xy = sum(
        (a - mx) * (b - my)
        for a, b in zip(x, y)
    )

    return max(-1.0, min(1.0, xy / math.sqrt(xx * yy)))


def reproduce(claim):
    if claim.get("algorithm") != ALGORITHM:
        raise ValueError("Unsupported algorithm")

    observations = claim["observations"]

    x = observations["x"]
    y = observations["y"]

    computed = pearson(x, y)

    reported = claim["reported_r"]

    if (
        isinstance(reported, bool)
        or not isinstance(reported, (int, float))
        or not math.isfinite(reported)
    ):
        raise ValueError("Invalid reported statistic")

    tolerance = 1e-10

    return {
        "algorithm": ALGORITHM,
        "computed_r": computed,
        "reported_r": reported,
        "reproduced": abs(computed - reported) <= tolerance,
        "observations": len(x),
        "observations_hash": digest(observations),
        "tolerance": tolerance,
    }


def verify_claim(claim):
    expected = claim.get("claim_hash")

    payload = {
        k: v
        for k, v in claim.items()
        if k != "claim_hash"
    }

    integrity = (
        isinstance(expected, str)
        and digest(payload) == expected
    )

    result = reproduce(claim)

    return {
        "integrity_valid": integrity,
        "statistical_verification": result,
        "verified": integrity and result["reproduced"],
    }


def seal_claim(claim):
    payload = {
        k: v
        for k, v in claim.items()
        if k != "claim_hash"
    }

    return {
        **payload,
        "claim_hash": digest(payload),
    }
