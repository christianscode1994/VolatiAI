import math


def validate_probability(value):
    if not isinstance(value, (int, float)):
        raise ValueError("Probability must be numeric")

    if not math.isfinite(value):
        raise ValueError("Probability must be finite")

    if not 0 <= value <= 1:
        raise ValueError("Probability outside [0,1]")


def conservative_path_confidence(edges):
    """
    Conservative upper bound on joint confidence.

    Does not assume edge independence.
    Does not establish causal validity.
    """

    if not edges:
        return 0.0

    for edge in edges:
        validate_probability(edge)

    return min(edges)


def independent_path_confidence(edges):
    """
    Multiplication is appropriate only if the
    supplied confidence events are independent.

    This function does not establish independence.
    """

    if not edges:
        return 0.0

    result = 1.0

    for edge in edges:
        validate_probability(edge)
        result *= edge

    return result


def graph_path_report(edges):
    return {
        "conservative_joint_upper_bound":
            conservative_path_confidence(edges),
        "independence_assumption_estimate":
            independent_path_confidence(edges),
        "causality_established": False,
        "independence_verified": False
    }
