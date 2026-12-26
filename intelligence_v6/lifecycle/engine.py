import hashlib
import json
from collections import defaultdict
from datetime import datetime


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

    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.tzinfo is None:
        raise ValueError("Timezone required")

    return result


def edge_identity(edge):
    if not isinstance(edge, dict):
        raise ValueError("Invalid edge")

    source = edge.get("source")
    target = edge.get("target")

    if not isinstance(source, str) or not source:
        raise ValueError("Invalid source")

    if not isinstance(target, str) or not target:
        raise ValueError("Invalid target")

    relation = edge.get(
        "relation",
        edge.get("relationship"),
    )

    if not isinstance(relation, str) or not relation:
        raise ValueError("Missing relationship type")

    return (
        source,
        target,
        relation,
    )


def normalize_snapshot(snapshot):
    if not isinstance(snapshot, dict):
        raise ValueError("Invalid snapshot")

    timestamp = snapshot.get("timestamp")

    parse_timestamp(timestamp)

    edges = snapshot.get("edges")

    if not isinstance(edges, list):
        raise ValueError("Invalid edge collection")

    mapping = {}

    for edge in edges:
        identity = edge_identity(edge)

        if identity in mapping:
            raise ValueError(
                "Duplicate relationship in snapshot"
            )

        mapping[identity] = edge

    return {
        "timestamp": timestamp,
        "edges": mapping,
        "content_hash": digest(snapshot),
    }


def analyze(snapshots):
    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError("No snapshots")

    normalized = [
        normalize_snapshot(snapshot)
        for snapshot in snapshots
    ]

    normalized.sort(
        key=lambda item:
            parse_timestamp(item["timestamp"])
    )

    timestamps = [
        item["timestamp"]
        for item in normalized
    ]

    if len(timestamps) != len(set(timestamps)):
        raise ValueError("Duplicate snapshot timestamps")

    histories = defaultdict(list)

    evolution = []

    previous = {}

    for index, snapshot in enumerate(normalized):
        current = snapshot["edges"]

        previous_keys = set(previous)
        current_keys = set(current)

        added = current_keys - previous_keys
        removed = previous_keys - current_keys

        changed = {
            key
            for key in previous_keys & current_keys
            if digest(previous[key]) != digest(current[key])
        }

        evolution.append({
            "index": index,
            "timestamp": snapshot["timestamp"],
            "edge_count": len(current),
            "added": len(added),
            "removed": len(removed),
            "changed": len(changed),
            "unchanged": (
                len(current_keys & previous_keys)
                - len(changed)
            ),
        })

        for identity, edge in current.items():
            histories[identity].append({
                "index": index,
                "timestamp": snapshot["timestamp"],
                "edge_hash": digest(edge),
            })

        previous = current

    relationships = []

    for identity in sorted(histories):
        observations = histories[identity]

        indices = [
            item["index"]
            for item in observations
        ]

        gaps = sum(
            right - left > 1
            for left, right in zip(
                indices,
                indices[1:],
            )
        )

        relationships.append({
            "source": identity[0],
            "target": identity[1],
            "relation": identity[2],
            "first_observed":
                observations[0]["timestamp"],
            "last_observed":
                observations[-1]["timestamp"],
            "observed_snapshots":
                len(observations),
            "total_snapshots":
                len(normalized),
            "persistence_fraction":
                len(observations) / len(normalized),
            "reappearance_count": gaps,
            "currently_present":
                indices[-1] == len(normalized) - 1,
            "observations": observations,
        })

    report = {
        "schema": "volatiai-graph-lifecycle-v1",
        "snapshot_count": len(normalized),
        "evolution": evolution,
        "relationships": relationships,
        "interpretation": (
            "Historical persistence is descriptive "
            "and not statistical confidence"
        ),
    }

    report["report_hash"] = digest(report)

    return report
