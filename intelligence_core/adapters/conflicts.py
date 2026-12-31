from intelligence_core.contradictions import (
    compare_observations,
)


def adapt_conflict(left, right, tolerance=0):
    conflict = compare_observations(
        left,
        right,
        tolerance=tolerance,
    )

    return {
        "left": conflict.left,
        "right": conflict.right,
        "category": conflict.category.value,
        "explanation": conflict.explanation,
    }
