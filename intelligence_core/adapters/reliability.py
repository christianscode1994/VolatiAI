from intelligence_core.reliability import (
    ReliabilityVector,
)


def adapt_reliability(metrics):
    required = [
        "availability",
        "freshness",
        "completeness",
        "consistency",
        "reproducibility",
    ]

    missing = [
        key for key in required
        if key not in metrics
    ]

    if missing:
        raise ValueError(
            f"Missing reliability fields: {missing}"
        )

    vector = ReliabilityVector(
        **{
            key: metrics[key]
            for key in required
        }
    )

    vector.validate()

    return {
        "dimensions": metrics,
        "minimum": vector.minimum(),
        "geometric_mean":
            vector.geometric_mean(),
    }
