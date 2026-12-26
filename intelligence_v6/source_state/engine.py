import hashlib
import json
import math
import re
from collections import defaultdict
from datetime import datetime


SOURCE_PATTERN = re.compile(
    r"^source:([a-z0-9][a-z0-9._-]*):(healthy|failed):(.+)$"
)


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


def parse_timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Invalid timestamp")

    parsed = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if parsed.tzinfo is None:
        raise ValueError("Timezone required")

    return parsed


def normalize_edge(edge):
    if not isinstance(edge, dict):
        raise ValueError("Invalid edge")

    source = edge.get("source", edge.get("from"))
    target = edge.get("target", edge.get("to"))

    if not isinstance(source, str) or not source:
        raise ValueError("Invalid source")

    if not isinstance(target, str) or not target:
        raise ValueError("Invalid target")

    if (
        "source" in edge
        and "from" in edge
        and edge["source"] != edge["from"]
    ):
        raise ValueError("Conflicting source fields")

    if (
        "target" in edge
        and "to" in edge
        and edge["target"] != edge["to"]
    ):
        raise ValueError("Conflicting target fields")

    relation = edge.get("relation")

    if not isinstance(relation, str) or not relation:
        raise ValueError("Invalid relation")

    weight = edge.get("weight")

    if weight is not None:
        if (
            isinstance(weight, bool)
            or not isinstance(weight, (int, float))
            or not math.isfinite(weight)
        ):
            raise ValueError("Invalid weight")

    match = SOURCE_PATTERN.fullmatch(source)

    if not match:
        raise ValueError(
            "Unsupported source-health identifier"
        )

    source_id, health, detail = match.groups()

    if target != f"claim:{source_id}":
        raise ValueError(
            "Source and claim identifiers disagree"
        )

    return {
        "source_id": source_id,
        "claim_id": target,
        "health": health,
        "detail": detail,
        "relation": relation,
        "weight": weight,
        "original_hash": digest(edge),
    }



def analyze(snapshots):
    from collections import defaultdict

    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError("No snapshots")

    ordered = sorted(
        snapshots,
        key=lambda s: parse_timestamp(s["timestamp"])
    )

    timestamps = [s["timestamp"] for s in ordered]

    if len(timestamps) != len(set(timestamps)):
        raise ValueError("Duplicate timestamps")

    histories = defaultdict(list)

    for index, snapshot in enumerate(ordered):
        edges = snapshot.get("edges")

        if not isinstance(edges, list):
            raise ValueError("Invalid edge collection")

        grouped = defaultdict(list)

        for edge in edges:
            normalized = normalize_edge(edge)

            key = (
                normalized["source_id"],
                normalized["claim_id"]
            )

            grouped[key].append(normalized)

        for key, observations in grouped.items():
            states = {o["health"] for o in observations}

            if states == {"healthy"}:
                state = "healthy"
            elif states == {"failed"}:
                state = "failed"
            else:
                state = "mixed"

            histories[key].append({
                "snapshot_index": index,
                "timestamp": snapshot["timestamp"],
                "state": state,
                "observations": sorted(
                    observations,
                    key=lambda o: (
                        o["health"],
                        o["detail"],
                        o["original_hash"]
                    )
                )
            })

    relationships = []

    for key in sorted(histories):
        recorded = {
            item["snapshot_index"]: item
            for item in histories[key]
        }

        timeline = []

        for index, timestamp in enumerate(timestamps):
            if index in recorded:
                timeline.append(recorded[index])
            else:
                timeline.append({
                    "snapshot_index": index,
                    "timestamp": timestamp,
                    "state": "missing",
                    "observations": []
                })

        events = []
        failure_episodes = 0
        recovery_episodes = 0

        previous = None

        for item in timeline:
            state = item["state"]

            if previous is None:
                events.append({
                    "type": "first_observed"
                    if state != "missing"
                    else "initially_missing",
                    "timestamp": item["timestamp"],
                    "state": state
                })

            elif state != previous:
                events.append({
                    "type": "state_transition",
                    "timestamp": item["timestamp"],
                    "from": previous,
                    "to": state
                })

            if state == "failed" and previous != "failed":
                failure_episodes += 1

            if previous == "failed" and state == "healthy":
                recovery_episodes += 1

            previous = state

        healthy = sum(
            item["state"] == "healthy"
            for item in timeline
        )

        failed = sum(
            item["state"] == "failed"
            for item in timeline
        )

        mixed = sum(
            item["state"] == "mixed"
            for item in timeline
        )

        missing = sum(
            item["state"] == "missing"
            for item in timeline
        )

        relationships.append({
            "source_id": key[0],
            "claim_id": key[1],
            "first_observed": next(
                (
                    item["timestamp"]
                    for item in timeline
                    if item["state"] != "missing"
                ),
                None
            ),
            "last_observed": next(
                (
                    item["timestamp"]
                    for item in reversed(timeline)
                    if item["state"] != "missing"
                ),
                None
            ),
            "latest_state": timeline[-1]["state"],
            "healthy_snapshots": healthy,
            "failed_snapshots": failed,
            "mixed_snapshots": mixed,
            "missing_snapshots": missing,
            "failure_episodes": failure_episodes,
            "recovery_episodes": recovery_episodes,
            "observed_snapshots": len(timeline) - missing,
            "total_snapshots": len(timeline),
            "events": events,
            "timeline": timeline,
            "interpretation": (
                "Collection health only; not factual truth"
            )
        })

    report = {
        "schema": "volatiai-source-state-lifecycle-v2",
        "snapshot_count": len(ordered),
        "relationship_count": len(relationships),
        "relationships": relationships,
        "statistical_verification": "not_applicable",
        "causality_established": False
    }

    report["report_hash"] = digest(report)

    return report
