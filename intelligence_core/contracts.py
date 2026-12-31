from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json


def canonical_hash(value):
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    return sha256(encoded).hexdigest()


def parse_time(value):
    if not isinstance(value, str):
        raise ValueError("Timestamp must be a string")

    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        raise ValueError(
            "Timestamp must include timezone"
        )

    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class Observation:
    identifier: str
    source: str
    metric: str
    value: float
    unit: str
    valid_time: str
    observed_time: str
    evidence_hash: str

    def validate(self):
        if not all([
            self.identifier,
            self.source,
            self.metric,
            self.unit,
            self.evidence_hash,
        ]):
            raise ValueError(
                "Missing observation provenance"
            )

        valid = parse_time(self.valid_time)
        observed = parse_time(self.observed_time)

        if observed < valid:
            raise ValueError(
                "Observation precedes valid time"
            )

        if not isinstance(self.value, (int, float)):
            raise ValueError(
                "Observation value must be numeric"
            )

        import math

        if not math.isfinite(self.value):
            raise ValueError(
                "Observation value must be finite"
            )

        return True
