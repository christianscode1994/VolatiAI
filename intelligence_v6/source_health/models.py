"""Data models for source-health intelligence."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Literal, Optional

HealthState = Literal["healthy", "failed", "unknown"]


@dataclass(frozen=True)
class Observation:
    timestamp: str
    state: HealthState = "unknown"
    detail: str = ""
    source_id: str = ""


@dataclass
class SourceHealthSummary:
    source_id: str
    first_observed: str
    last_observed: str
    current_state: HealthState
    observation_count: int
    healthy_count: int
    failed_count: int
    unknown_count: int
    transition_count: int
    failure_episodes: int
    recovery_count: int
    current_failure_duration_seconds: Optional[float]
    longest_failure_duration_seconds: float
    mean_failure_duration_seconds: Optional[float]
    repeated_failure: bool
    missing_intervals: list = field(default_factory=list)
    mixed_observations: bool = False

    def to_dict(self) -> dict:
        return asdict(self)
