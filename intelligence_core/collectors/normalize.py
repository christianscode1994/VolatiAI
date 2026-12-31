from copy import deepcopy

from intelligence_core.contracts import (
    canonical_hash,
)


def normalize(contract, record):
    contract.validate()

    if not isinstance(record, dict):
        raise ValueError(
            "Collector record must be an object"
        )

    original = deepcopy(record)

    return {
        "version": 1,
        "collector": contract.identifier,
        "metric": contract.metric,
        "unit": contract.unit,
        "source_license": contract.license,
        "original": original,
        "original_hash": canonical_hash(original),
    }


def restore(envelope):
    original = deepcopy(
        envelope["original"]
    )

    if canonical_hash(original) != envelope[
        "original_hash"
    ]:
        raise ValueError(
            "Original record hash mismatch"
        )

    return original
