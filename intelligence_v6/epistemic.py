def evidence_level(evidence):
    """
    Levels are conditional on explicit verification.

    No automatic promotion from self-reported flags.
    """

    if not evidence.get("signature_verified"):
        return "E0"

    if not evidence.get("statistics_reproduced"):
        return "E1"

    if not evidence.get("robustness_validated"):
        return "E2"

    if not evidence.get("independent_replication"):
        return "E3"

    return "E4"


def explain_evidence(evidence):
    level = evidence_level(evidence)

    return {
        "level": level,
        "causality_established": False,
        "limitations": evidence.get(
            "limitations",
            [],
        ),
        "interpretation": {
            "E0": "Unverified observation",
            "E1": "Integrity verified",
            "E2": "Computation reproduced",
            "E3": "Robustness validated",
            "E4": "Independently replicated",
        }[level],
    }
