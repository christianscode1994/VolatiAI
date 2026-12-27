"""Deterministic historical source-health analysis.

Operational metadata is deliberately separate from verified evidence.
"""

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone


SCHEMA = "volatiai.source-health-history.v1"


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Timestamp must be a string")

    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        raise ValueError("Timezone required")

    return result.astimezone(timezone.utc)


def normalize(records):
    """Validate and sort normalized observations."""

    normalized = []
    seen = set()

    for record in records:
        source = record["source"]
        observed_at = record["observed_at"]
        state = record["state"]
        snapshot_hash = record["snapshot_hash"]

        if not isinstance(source, str) or not source:
            raise ValueError("Invalid source")

        if state not in (
            "healthy",
            "failed",
            "mixed",
            "missing",
        ):
            raise ValueError("Invalid state")

        parsed = timestamp(observed_at)

        if not isinstance(snapshot_hash, str) or len(snapshot_hash) != 64:
            raise ValueError("Invalid snapshot hash")

        try:
            bytes.fromhex(snapshot_hash)
        except ValueError:
            raise ValueError("Snapshot hash is not hexadecimal")

        normalized_time = (
            parsed.isoformat().replace("+00:00", "Z")
        )

        identity = (source, normalized_time)

        if identity in seen:
            raise ValueError("Duplicate source observation")

        seen.add(identity)

        normalized.append({
            "source": source,
            "observed_at": normalized_time,
            "state": state,
            "snapshot_hash": snapshot_hash,
        })

    return sorted(
        normalized,
        key=lambda x: (
            x["source"],
            x["observed_at"],
            x["snapshot_hash"],
        ),
    )


def analyze(records, expected_sources):
    records = normalize(records)

    expected_sources = set(expected_sources)

    if len(expected_sources) != 211:
        raise ValueError(
            "Expected exactly 211 distinct sources"
        )

    unknown = {
        record["source"] for record in records
    } - expected_sources

    if unknown:
        raise ValueError(
            f"Unknown sources: {sorted(unknown)}"
        )

    by_source = {
        source: [] for source in sorted(expected_sources)
    }

    for record in records:
        by_source[record["source"]].append(record)

    summaries = []
    transitions = []

    for source, history in by_source.items():
        counts = Counter(
            record["state"] for record in history
        )

        failures = []
        missing_intervals = []
        previous = None
        failure_start = None
        missing_start = None
        recoveries = 0
        repeated_failures = False
        consecutive_failures = 0

        for record in history:
            state = record["state"]

            if state == "failed":
                consecutive_failures += 1
                if consecutive_failures >= 2:
                    repeated_failures = True
            else:
                consecutive_failures = 0

            if previous and previous["state"] != state:
                transitions.append({
                    "source": source,
                    "at": record["observed_at"],
                    "from": previous["state"],
                    "to": state,
                })

            if state == "failed" and failure_start is None:
                failure_start = record["observed_at"]

            if state != "failed" and failure_start:
                failures.append({
                    "first_failed_observation": failure_start,
                    "first_nonfailed_observation": record["observed_at"],
                    "observed_interval_seconds": int(
                        (
                            timestamp(record["observed_at"])
                            - timestamp(failure_start)
                        ).total_seconds()
                    ),
                })
                failure_start = None

            if state == "missing" and missing_start is None:
                missing_start = record["observed_at"]

            if state != "missing" and missing_start:
                missing_intervals.append({
                    "first_missing_observation": missing_start,
                    "first_present_observation": record["observed_at"],
                })
                missing_start = None

            if (
                previous
                and previous["state"] == "failed"
                and state == "healthy"
            ):
                recoveries += 1

            previous = record

        observed = (
            counts["healthy"]
            + counts["failed"]
            + counts["mixed"]
        )

        summaries.append({
            "source": source,
            "current_collection_state": (
                history[-1]["state"]
                if history else "unknown"
            ),
            "data_integrity_state": "not_verified",
            "counts": {
                key: counts[key]
                for key in (
                    "healthy",
                    "failed",
                    "mixed",
                    "missing",
                )
            },
            "observed_healthy_fraction": (
                counts["healthy"] / observed
                if observed else None
            ),
            "repeated_failures": repeated_failures,
            "recovery_count": recoveries,
            "failure_intervals": failures,
            "missing_intervals": missing_intervals,
            "open_failure_since": failure_start,
            "open_missing_since": missing_start,
        })

    result = {
        "schema": SCHEMA,
        "source_count": len(expected_sources),
        "observation_count": len(records),
        "sources": summaries,
        "transitions": transitions,
        "observations": records,
        "limitations": [
            "Observation intervals are not exact outage durations.",
            "Missing observations do not prove source failure.",
            "Observed availability is not continuous-time uptime.",
            "Snapshot hashes do not establish source authenticity.",
            "Operational health does not establish evidence validity.",
            "Statistical verification must be performed independently.",
        ],
    }

    result["report_sha256"] = digest(result)

    return result


def verify(report):
    if report.get("schema") != SCHEMA:
        raise ValueError("Unsupported schema")

    supplied = report.get("report_sha256")

    payload = {
        key: value
        for key, value in report.items()
        if key != "report_sha256"
    }

    if digest(payload) != supplied:
        raise ValueError("Report hash mismatch")

    if report.get("source_count") != 211:
        raise ValueError("Source count mismatch")

    return True
