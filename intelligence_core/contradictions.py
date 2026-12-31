from dataclasses import dataclass
from enum import Enum


class ConflictType(str, Enum):
    MEASUREMENT = "measurement_conflict"
    TEMPORAL = "temporal_revision"
    STATISTICAL = "statistical_tension"
    DIVERGENCE = "economic_divergence"
    NONE = "no_conflict"


@dataclass(frozen=True)
class Conflict:
    left: str
    right: str
    category: ConflictType
    explanation: str


def compare_observations(
    left,
    right,
    tolerance=0.0,
):
    left.validate()
    right.validate()

    if tolerance < 0:
        raise ValueError(
            "Tolerance cannot be negative"
        )

    if (
        left.metric != right.metric
        or left.unit != right.unit
    ):
        return Conflict(
            left.identifier,
            right.identifier,
            ConflictType.DIVERGENCE,
            "Different metrics or units; "
            "not a verified contradiction",
        )

    if left.valid_time != right.valid_time:
        return Conflict(
            left.identifier,
            right.identifier,
            ConflictType.NONE,
            "Different valid times",
        )

    difference = abs(
        left.value - right.value
    )

    if difference <= tolerance:
        category = ConflictType.NONE
        explanation = (
            "Values agree within tolerance"
        )
    elif left.source == right.source:
        category = ConflictType.TEMPORAL
        explanation = (
            "Same-source values differ; "
            "revision requires verification"
        )
    else:
        category = ConflictType.MEASUREMENT
        explanation = (
            "Different sources report "
            "incompatible measurements"
        )

    return Conflict(
        left.identifier,
        right.identifier,
        category,
        explanation,
    )
