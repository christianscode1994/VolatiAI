"""Read-only historical graph lifecycle analysis."""

import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOTS = ROOT / "data/graph_snapshot.json"


def parse_time(value):
    if not isinstance(value, str):
        raise ValueError("Invalid timestamp")

    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone")

    return dt.astimezone(timezone.utc)


def edge_identity(edge):
    if isinstance(edge, dict):
        pairs = [
            ("a", "b"),
            ("source", "target"),
            ("from", "to"),
        ]

        for left, right in pairs:
            a = edge.get(left)
            b = edge.get(right)

            if isinstance(a, str) and isinstance(b, str):
                if a != b:
                    return tuple(sorted((a, b)))

    if isinstance(edge, (list, tuple)) and len(edge) >= 2:
        a, b = edge[:2]

        if isinstance(a, str) and isinstance(b, str):
            if a != b:
                return tuple(sorted((a, b)))

    return None


def edge_correlation(edge):
    if not isinstance(edge, dict):
        return None

    for field in ("corr", "correlation", "r"):
        value = edge.get(field)

        if isinstance(value, (int, float)) \
                and not isinstance(value, bool) \
                and math.isfinite(value) \
                and -1 <= value <= 1:
            return float(value)

    return None


def load_snapshots(path=SNAPSHOTS):
    with Path(path).open(encoding="utf-8") as f:
        data = json.load(f)

    snapshots = data.get("snapshots")

    if not isinstance(snapshots, list):
        raise ValueError("Expected snapshots list")

    result = []

    for index, snapshot in enumerate(snapshots):
        if not isinstance(snapshot, dict):
            raise ValueError("Invalid snapshot")

        edges = snapshot.get("edges", [])

        if not isinstance(edges, list):
            raise ValueError("Expected edges list")

        timestamp = parse_time(snapshot["timestamp"])

        normalized = {}
        unsupported = 0

        for edge in edges:
            key = edge_identity(edge)

            if key is None:
                unsupported += 1
                continue

            if key in normalized:
                raise ValueError(
                    f"Duplicate edge in snapshot {index}"
                )

            normalized[key] = {
                "correlation": edge_correlation(edge)
            }

        result.append({
            "timestamp": timestamp,
            "edges": normalized,
            "reported_edges": len(edges),
            "unsupported_edges": unsupported
        })

    result.sort(key=lambda x: x["timestamp"])

    timestamps = [s["timestamp"] for s in result]

    if len(timestamps) != len(set(timestamps)):
        raise ValueError("Duplicate snapshot timestamps")

    return result


def analyze(snapshots):
    if not snapshots:
        return {
            "snapshot_count": 0,
            "edges": [],
            "transitions": []
        }

    edge_history = defaultdict(list)
    transitions = []

    for index, snapshot in enumerate(snapshots):
        for key, metrics in snapshot["edges"].items():
            edge_history[key].append({
                "snapshot": index,
                "timestamp": snapshot["timestamp"].isoformat(),
                "correlation": metrics["correlation"]
            })

        if index:
            previous = set(snapshots[index-1]["edges"])
            current = set(snapshot["edges"])

            transitions.append({
                "from": snapshots[index-1]["timestamp"].isoformat(),
                "to": snapshot["timestamp"].isoformat(),
                "added": len(current - previous),
                "removed": len(previous - current),
                "retained": len(previous & current)
            })

    edges = []

    for key, observations in sorted(edge_history.items()):
        correlations = [
            o["correlation"]
            for o in observations
            if o["correlation"] is not None
        ]

        edges.append({
            "a": key[0],
            "b": key[1],
            "observed_snapshots": len(observations),
            "persistence_ratio": round(
                len(observations) / len(snapshots), 6
            ),
            "first_seen": observations[0]["timestamp"],
            "last_seen": observations[-1]["timestamp"],
            "correlation_min": (
                min(correlations) if correlations else None
            ),
            "correlation_max": (
                max(correlations) if correlations else None
            ),
            "correlation_observations": len(correlations)
        })

    start = snapshots[0]["timestamp"]
    end = snapshots[-1]["timestamp"]

    return {
        "schema": "volatiai.lifecycle.v5",
        "snapshot_count": len(snapshots),
        "first_snapshot": start.isoformat(),
        "last_snapshot": end.isoformat(),
        "duration_hours": round(
            (end-start).total_seconds() / 3600, 3
        ),
        "unique_edges": len(edges),
        "fully_persistent_edges": sum(
            e["observed_snapshots"] == len(snapshots)
            for e in edges
        ),
        "unsupported_edges": sum(
            s["unsupported_edges"] for s in snapshots
        ),
        "transitions": transitions,
        "edges": edges,
        "limitations": [
            "Persistence is not proof of statistical validity",
            "Snapshot frequency affects persistence estimates",
            "Historical coverage may be too short for long-term claims"
        ]
    }


def main():
    snapshots = load_snapshots()
    result = analyze(snapshots)

    print(json.dumps(
        result,
        indent=2,
        sort_keys=True,
        allow_nan=False
    ))


if __name__ == "__main__":
    main()
