"""Stateless statistical verification from timestamped observations."""

import hashlib
import json
import math
import statistics
from datetime import datetime, timezone


def canonical(obj):
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False
    )


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()




def parse_timestamp(value):
    """Preserve calendar dates and normalize aware datetimes to UTC."""

    import re
    from datetime import date

    if not isinstance(value, str):
        raise ValueError("Timestamp must be a string")

    if re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        date.fromisoformat(value)
        return value

    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        raise ValueError(
            "Datetime requires explicit timezone"
        )

    return dt.astimezone(timezone.utc).isoformat()


def normalize(observations):
    if not isinstance(observations, list):
        raise ValueError("Expected observation list")

    result = {}

    for row in observations:
        if not isinstance(row, dict):
            raise ValueError("Invalid observation")

        timestamp = parse_timestamp(row["timestamp"])
        value = row["value"]

        if isinstance(value, bool) or not isinstance(
            value, (int, float)
        ) or not math.isfinite(value):
            raise ValueError("Invalid numerical value")

        if timestamp in result:
            raise ValueError("Duplicate timestamp")

        result[timestamp] = float(value)

    return result


def align(left, right):
    a = normalize(left)
    b = normalize(right)

    common = sorted(set(a) & set(b))

    return [
        {
            "timestamp": t,
            "x": a[t],
            "y": b[t]
        }
        for t in common
    ]


def pearson(x, y):
    if len(x) != len(y) or len(x) < 4:
        raise ValueError("Insufficient paired observations")

    mx = statistics.mean(x)
    my = statistics.mean(y)

    xx = sum((v-mx)**2 for v in x)
    yy = sum((v-my)**2 for v in y)

    if xx == 0 or yy == 0:
        raise ValueError("Constant series")

    xy = sum(
        (a-mx)*(b-my)
        for a, b in zip(x, y)
    )

    return max(-1, min(1, xy/math.sqrt(xx*yy)))


def inference(r, n):
    if n < 5:
        raise ValueError("At least five observations required")

    clipped = max(-0.999999, min(0.999999, r))

    z = math.atanh(clipped)
    se = 1/math.sqrt(n-3)

    low = math.tanh(z-1.96*se)
    high = math.tanh(z+1.96*se)

    statistic = abs(z)/se
    p = math.erfc(statistic/math.sqrt(2))

    return {
        "p_value_approx": p,
        "ci95": [low, high],
        "method": "fisher_z_iid_approximation"
    }


def regression_predict(train_x, train_y, test_x):
    mx = statistics.mean(train_x)
    my = statistics.mean(train_y)

    variance = sum((v-mx)**2 for v in train_x)

    if variance == 0:
        raise ValueError("Constant training predictor")

    covariance = sum(
        (a-mx)*(b-my)
        for a, b in zip(train_x, train_y)
    )

    slope = covariance/variance
    intercept = my-slope*mx

    return [
        intercept+slope*x
        for x in test_x
    ]


def rmse(actual, predicted):
    return math.sqrt(statistics.mean(
        (a-p)**2
        for a, p in zip(actual, predicted)
    ))


def evaluate(rows, train_fraction=0.7):
    if not 0.5 <= train_fraction <= 0.9:
        raise ValueError("Invalid training fraction")

    if len(rows) < 20:
        raise ValueError("At least 20 aligned observations required")

    split = int(len(rows)*train_fraction)

    train = rows[:split]
    test = rows[split:]

    train_x = [r["x"] for r in train]
    train_y = [r["y"] for r in train]

    test_x = [r["x"] for r in test]
    test_y = [r["y"] for r in test]

    train_r = pearson(train_x, train_y)
    test_r = pearson(test_x, test_y)

    predictions = regression_predict(
        train_x, train_y, test_x
    )

    baseline = [statistics.mean(train_y)]*len(test_y)

    model_error = rmse(test_y, predictions)
    baseline_error = rmse(test_y, baseline)

    return {
        "n": len(rows),
        "train_n": len(train),
        "test_n": len(test),
        "train_correlation": train_r,
        "test_correlation": test_r,
        "train_inference": inference(train_r, len(train)),
        "test_inference": inference(test_r, len(test)),
        "model_rmse": model_error,
        "baseline_rmse": baseline_error,
        "improvement_fraction": (
            1-model_error/baseline_error
            if baseline_error > 0 else None
        ),
        "prediction_method": "contemporaneous_linear_regression",
        "warning": (
            "This evaluates held-out association, not a genuine "
            "future forecast unless predictor values are available "
            "before the target observations."
        )
    }


def create_bundle(source_a, source_b, left, right):
    rows = align(left, right)
    result = evaluate(rows)

    bundle = {
        "schema": "volatiai.statistics.v6",
        "source_a": source_a,
        "source_b": source_b,
        "observations": rows,
        "results": result,
        "methodology": {
            "alignment": "exact_utc_timestamp_intersection",
            "correlation": "pearson",
            "inference": "fisher_z_iid_approximation",
            "validation": "chronological_holdout",
            "baseline": "training_mean"
        },
        "limitations": [
            "No autocorrelation correction",
            "No multiple-testing correction",
            "No causal inference",
            "No future prediction claim"
        ]
    }

    bundle["sha256"] = digest(bundle)
    return bundle


def verify_bundle(bundle):
    if not isinstance(bundle, dict):
        return {"valid": False, "reason": "invalid_bundle"}

    stored = bundle.get("sha256")

    unsigned = {
        k: v for k, v in bundle.items()
        if k != "sha256"
    }

    if digest(unsigned) != stored:
        return {"valid": False, "reason": "hash_mismatch"}

    try:
        rows = bundle["observations"]

        left = [
            {"timestamp": r["timestamp"], "value": r["x"]}
            for r in rows
        ]

        right = [
            {"timestamp": r["timestamp"], "value": r["y"]}
            for r in rows
        ]

        expected = create_bundle(
            bundle["source_a"],
            bundle["source_b"],
            left,
            right
        )

        if expected != bundle:
            return {
                "valid": False,
                "reason": "recomputation_mismatch"
            }

    except (ValueError, KeyError, TypeError, ZeroDivisionError):
        return {
            "valid": False,
            "reason": "invalid_observations"
        }

    return {
        "valid": True,
        "scope": "independent_statistical_recomputation",
        "sha256": stored
    }
