from intelligence_core.contracts import (
    canonical_hash,
)


def should_recompute(previous, current):
    current_hash = canonical_hash(current)

    if previous is None:
        return {
            "recompute": True,
            "hash": current_hash,
            "reason": "first_observation",
        }

    previous_hash = canonical_hash(previous)

    return {
        "recompute":
            previous_hash != current_hash,
        "hash": current_hash,
        "reason":
            "changed"
            if previous_hash != current_hash
            else "unchanged",
    }
