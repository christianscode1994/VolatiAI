def assess_quality(edge):
    limitations = []

    if edge.get("causal") is True:
        limitations.append("causality_not_established")

    if edge.get("multiple_testing_adjusted") is not True:
        limitations.append("multiple_testing_not_verified")

    if not edge.get("evidence_hash"):
        limitations.append("missing_provenance")

    if not edge.get("confidence_interval_95"):
        limitations.append("uncertainty_not_quantified")

    return {
        "status": (
            "assessed"
            if not limitations
            else "limited"
        ),
        "limitations": limitations,
    }
