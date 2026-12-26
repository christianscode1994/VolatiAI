import math
import statistics


def walk_forward(values, minimum_train=12):
    if len(values) <= minimum_train:
        raise ValueError("Insufficient history")

    if any(
        isinstance(x, bool)
        or not isinstance(x, (int, float))
        or not math.isfinite(x)
        for x in values
    ):
        raise ValueError("Invalid history")

    predictions = []

    for index in range(minimum_train, len(values)):
        history = values[:index]

        # Persistence baseline.
        prediction = history[-1]

        predictions.append({
            "index": index,
            "prediction": prediction,
            "actual": values[index],
            "error": values[index] - prediction,
        })

    errors = [p["error"] for p in predictions]

    mae = statistics.fmean(
        abs(error) for error in errors
    )

    rmse = math.sqrt(
        statistics.fmean(
            error * error for error in errors
        )
    )

    return {
        "method": "walk_forward_persistence_baseline",
        "predictions": predictions,
        "mae": mae,
        "rmse": rmse,
        "lookahead_detected": False,
    }


def empirical_interval(errors, coverage=0.9):
    if not errors:
        raise ValueError("No errors")

    if not 0 < coverage < 1:
        raise ValueError("Invalid coverage")

    absolute = sorted(abs(x) for x in errors)

    index = min(
        len(absolute) - 1,
        math.ceil(coverage * (len(absolute) + 1)) - 1,
    )

    return {
        "radius": absolute[index],
        "nominal_coverage": coverage,
        "empirical_calibration_verified": False,
    }
