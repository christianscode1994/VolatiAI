import math
import statistics


def evaluate_intervals(
    actual,
    lower,
    upper,
):
    if not (
        len(actual)
        == len(lower)
        == len(upper)
    ):
        raise ValueError("Unequal lengths")

    if not actual:
        raise ValueError("Empty observations")

    covered = []

    widths = []

    for a, lo, hi in zip(actual, lower, upper):
        if not all(
            isinstance(v, (int, float))
            and not isinstance(v, bool)
            and math.isfinite(v)
            for v in (a, lo, hi)
        ):
            raise ValueError("Invalid interval")

        if lo > hi:
            raise ValueError("Reversed interval")

        covered.append(lo <= a <= hi)
        widths.append(hi - lo)

    return {
        "empirical_coverage":
            statistics.fmean(covered),
        "mean_interval_width":
            statistics.fmean(widths),
        "observations": len(actual),
    }


def error_drift(errors):
    if len(errors) < 8:
        return {
            "status": "insufficient_data",
        }

    middle = len(errors) // 2

    first = statistics.fmean(
        abs(x) for x in errors[:middle]
    )

    second = statistics.fmean(
        abs(x) for x in errors[middle:]
    )

    return {
        "status": "descriptive",
        "first_half_mae": first,
        "second_half_mae": second,
        "change": second - first,
    }
