from dataclasses import dataclass, asdict

from intelligence_core.contracts import (
    canonical_hash,
    parse_time,
)


@dataclass(frozen=True)
class EvidenceEnvelope:
    version: int
    identifier: str
    kind: str
    source: str
    observed_at: str
    valid_at: str
    payload: dict
    provenance: tuple

    def validate(self):
        if self.version != 1:
            raise ValueError(
                "Unsupported envelope version"
            )

        if not all([
            self.identifier,
            self.kind,
            self.source,
            self.provenance,
        ]):
            raise ValueError(
                "Incomplete evidence envelope"
            )

        parse_time(self.observed_at)
        parse_time(self.valid_at)

        if not isinstance(self.payload, dict):
            raise ValueError(
                "Payload must be an object"
            )

        return True

    def digest(self):
        self.validate()
        return canonical_hash(asdict(self))
