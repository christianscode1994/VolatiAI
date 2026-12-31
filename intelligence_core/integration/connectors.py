from dataclasses import dataclass
from copy import deepcopy

from intelligence_core.contracts import (
    canonical_hash,
)


@dataclass(frozen=True)
class ConnectorContract:
    identifier: str
    version: str
    source: str
    input_schema: str
    output_schema: str
    allowed_hosts: tuple
    license_reference: str

    def validate(self):
        if not all([
            self.identifier,
            self.version,
            self.source,
            self.input_schema,
            self.output_schema,
            self.license_reference,
        ]):
            raise ValueError(
                "Incomplete connector contract"
            )

        if not self.allowed_hosts:
            raise ValueError(
                "Connector has no allowed hosts"
            )

        return True


def normalize_connector_record(
    contract,
    record,
):
    contract.validate()

    if not isinstance(record, dict):
        raise ValueError(
            "Connector record must be an object"
        )

    original = deepcopy(record)

    return {
        "connector": contract.identifier,
        "version": contract.version,
        "source": contract.source,
        "original": original,
        "original_hash":
            canonical_hash(original),
    }


def restore_connector_record(envelope):
    original = deepcopy(
        envelope["original"]
    )

    if canonical_hash(original) != envelope[
        "original_hash"
    ]:
        raise ValueError(
            "Connector evidence hash mismatch"
        )

    return original
