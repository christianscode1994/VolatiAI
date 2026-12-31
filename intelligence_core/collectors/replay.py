from intelligence_core.contracts import (
    canonical_hash,
)

from .normalize import normalize


def replay(contract, records):
    contract.validate()

    outputs = [
        normalize(contract, record)
        for record in records
    ]

    return {
        "version": 1,
        "collector": contract.identifier,
        "input_hash": canonical_hash(records),
        "output_hash": canonical_hash(outputs),
        "outputs": outputs,
    }
