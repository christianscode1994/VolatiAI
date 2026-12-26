"""Analyze observations into operational health summaries. Deterministic: `now` is injected."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional
from .models import Observation, SourceHealthSummary

MISSING_INTERVAL_THRESHOLD_SECONDS = 6 * 3600


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def analyze_source(source_id, observations, now=None,
                   missing_threshold_seconds=MISSING_INTERVAL_THRESHOLD_SECONDS):
    if not observations:
        raise ValueError(f"no observations for source {source_id!r}")
    now = now or datetime.now(timezone.utc)
    obs = sorted(observations, key=lambda o: o.timestamp)
    first, last = obs[0], obs[-1]

    healthy = sum(1 for o in obs if o.state == "healthy")
    failed  = sum(1 for o in obs if o.state == "failed")
    unknown = sum(1 for o in obs if o.state == "unknown")

    failure_durations = []
    recovery_count = 0
    transition_count = 0
    failure_start = None
    prev_state = None
    for i, o in enumerate(obs):
        if i == 0:
            if o.state == "failed":
                failure_start = o.timestamp
        else:
            if prev_state is not None and o.state != prev_state:
                transition_count += 1
                if o.state == "failed":
                    failure_start = o.timestamp
                elif prev_state == "failed" and o.state == "healthy":
                    recovery_count += 1
                    if failure_start is not None:
                        dur = (_parse(o.timestamp) - _parse(failure_start)).total_seconds()
                        failure_durations.append(dur)
                        failure_start = None
        prev_state = o.state

    current_failure_duration = None
    if last.state == "failed" and failure_start is not None:
        current_failure_duration = (now - _parse(failure_start)).total_seconds()
        failure_durations.append(current_failure_duration)

    longest = max(failure_durations) if failure_durations else 0.0
    mean = (sum(failure_durations) / len(failure_durations)) if failure_durations else None

    missing = []
    for a, b in zip(obs, obs[1:]):
        gap = (_parse(b.timestamp) - _parse(a.timestamp)).total_seconds()
        if gap > missing_threshold_seconds:
            missing.append({"from": a.timestamp, "to": b.timestamp, "duration_seconds": gap})

    return SourceHealthSummary(
        source_id=source_id,
        first_observed=first.timestamp,
        last_observed=last.timestamp,
        current_state=last.state,
        observation_count=len(obs),
        healthy_count=healthy, failed_count=failed, unknown_count=unknown,
        transition_count=transition_count,
        failure_episodes=len(failure_durations),
        recovery_count=recovery_count,
        current_failure_duration_seconds=current_failure_duration,
        longest_failure_duration_seconds=longest,
        mean_failure_duration_seconds=mean,
        repeated_failure=len(failure_durations) >= 2,
        missing_intervals=missing,
        mixed_observations=(healthy > 0 and failed > 0),
    )
