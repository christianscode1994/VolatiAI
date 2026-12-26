"""Deterministic metadata publication for source-state artifacts."""
from __future__ import annotations
import argparse, hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..source_health.report import build_report, write_atomic, _canonical_json
from ..source_state.loader import (
    load_snapshots, observations_from_snapshot, snapshot_hash,
    observations_from_graph_snapshot, _timestamp_of,
)
from .lock import scoped_lock

METADATA_SCHEMA = "volatiai-source-state-metadata-v1"
METADATA_VERSION = 1
LIMITATIONS = [
    "Metadata describes observed source states, not source truth.",
    "Snapshot hashes are deterministic identifiers, not cryptographic signatures.",
    "Transition timestamps are bounded by snapshot cadence.",
    "Source-health success never substitutes for evidence verification.",
]


def compute_metadata_hash(metadata: dict) -> str:
    payload = {k: v for k, v in metadata.items() if k != "metadata_hash"}
    return hashlib.sha256(_canonical_json(payload).encode()).hexdigest()


def _iter_snapshot_items(snapshot: dict):
    """Yield per-source items from a snapshot, trying multiple schemas."""
    for key in ("sources", "edges", "observations", "items", "records",
                "relationships", "nodes", "entries", "data"):
        c = snapshot.get(key)
        if isinstance(c, list):
            for item in c:
                if isinstance(item, dict):
                    yield item
        elif isinstance(c, dict):
            for k, v in c.items():
                if isinstance(v, dict):
                    merged = dict(v)
                    merged.setdefault("source_id", k)
                    yield merged


def _build_snapshot_trend(snapshots_list) -> list:
    """Per-snapshot health counts. Deterministic."""
    trend = []
    for snap in snapshots_list:
        if not isinstance(snap, dict):
            continue
        ts = _timestamp_of(snap)
        healthy = failed = unknown = 0
        for item in _iter_snapshot_items(snap):
            state = str(item.get("health") or item.get("state")
                        or item.get("status") or "unknown").lower()
            if state == "healthy":
                healthy += 1
            elif state == "failed":
                failed += 1
            else:
                unknown += 1
        trend.append({
            "timestamp": ts,
            "snapshot_hash": snapshot_hash(snap),
            "healthy": healthy, "failed": failed, "unknown": unknown,
            "total": healthy + failed + unknown,
        })
    return trend


def _deterministic_generated_at(snapshots_list) -> str:
    """Use the latest snapshot timestamp for deterministic output."""
    ts_list = [s.get("timestamp") for s in snapshots_list
               if isinstance(s, dict) and s.get("timestamp")]
    if ts_list:
        return max(ts_list)
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _build_transitions(obs_by_source):
    transitions = []
    for sid in sorted(obs_by_source):
        obs = sorted(obs_by_source[sid], key=lambda o: o.timestamp)
        prev = None
        for i, o in enumerate(obs):
            if i == 0:
                transitions.append({"source_id": sid, "timestamp": o.timestamp,
                                    "type": "first_observed", "to": o.state})
            elif prev is not None and o.state != prev:
                transitions.append({"source_id": sid, "timestamp": o.timestamp,
                                    "type": "state_transition",
                                    "from": prev, "to": o.state})
            prev = o.state
    return transitions


def build_metadata_from_snapshots(snapshot_source, generated_at=None):
    """snapshot_source: directory of *.json files OR single graph_snapshot.json."""
    src = Path(snapshot_source)
    hashes = []
    obs_by_source = {}
    from_graph = False
    snapshots_list = []

    if src.is_file():
        obs_by_source, hashes = observations_from_graph_snapshot(src)
        from_graph = True
        try:
            data = json.loads(src.read_text(encoding="utf-8"))
            snapshots_list = data.get("snapshots", [])
            if isinstance(snapshots_list, dict):
                snapshots_list = list(snapshots_list.values())
        except Exception:
            snapshots_list = []
    elif src.is_dir():
        snapshots_list = load_snapshots(src)
        for snap in snapshots_list:
            hashes.append(snapshot_hash(snap))
            for obs in observations_from_snapshot(snap):
                obs_by_source.setdefault(obs.source_id, []).append(obs)
    else:
        raise FileNotFoundError(f"snapshot source not found: {src}")

    if generated_at is None:
        generated_at = _deterministic_generated_at(snapshots_list)

    trend = _build_snapshot_trend(snapshots_list)

    if from_graph:
        report = build_report(obs_by_source, hashes, generated_at,
                              missing_threshold_seconds=10**9,
                              snapshot_trend=trend)
    else:
        report = build_report(obs_by_source, hashes, generated_at,
                              snapshot_trend=trend)

    observations = []
    for sid in sorted(obs_by_source):
        for o in obs_by_source[sid]:
            observations.append({"source_id": sid, "timestamp": o.timestamp,
                                 "state": o.state, "detail": o.detail})
    transitions = _build_transitions(obs_by_source)
    relationships = [{"key": s["source_id"], "current_state": s["current_state"],
                      "observation_count": s["observation_count"],
                      "transition_count": s["transition_count"]}
                     for s in report["sources"]]
    availability = {
        "sources_total": len(report["sources"]),
        "sources_currently_healthy": sum(1 for s in report["sources"] if s["current_state"] == "healthy"),
        "sources_currently_failed": sum(1 for s in report["sources"] if s["current_state"] == "failed"),
        "sources_with_transitions": sum(1 for s in report["sources"] if s["transition_count"] > 0),
        "sources_with_repeated_failures": sum(1 for s in report["sources"] if s["repeated_failure"]),
        "sources_with_missing_intervals": sum(1 for s in report["sources"] if s["missing_intervals"]),
    }
    metadata = {
        "schema": METADATA_SCHEMA, "version": METADATA_VERSION,
        "generated_at": generated_at,
        "relationship_count": len(relationships), "relationships": relationships,
        "observation_count": len(observations), "observations": observations,
        "transition_count": len(transitions), "transitions": transitions,
        "snapshot_hashes": sorted(hashes),
        "snapshot_trend": trend,
        "availability_metrics": availability,
        "limitations": LIMITATIONS,
    }
    metadata["metadata_hash"] = compute_metadata_hash(metadata)
    return metadata, report


def publish(metadata, report, out_dir):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    with scoped_lock(out_dir / ".publish.lock"):
        write_atomic(out_dir / "metadata.json",
                     json.dumps(metadata, indent=2, sort_keys=True))
        write_atomic(out_dir / "source_health_report.json",
                     json.dumps(report, indent=2, sort_keys=True))
        from ..source_health.report import render_dashboard_summary
        write_atomic(out_dir / "source_health_dashboard.txt",
                     render_dashboard_summary(report))


def verify_metadata_integrity(metadata_path, report_path):
    mp = Path(metadata_path); rp = Path(report_path)
    errs = []
    if not mp.exists():
        errs.append("metadata_missing")
    else:
        m = json.loads(mp.read_text(encoding="utf-8"))
        if m.get("schema") != METADATA_SCHEMA:
            errs.append("metadata_schema_mismatch")
        if m.get("metadata_hash") != compute_metadata_hash(m):
            errs.append("metadata_hash_mismatch")
        if m.get("relationship_count") != len(m.get("relationships", [])):
            errs.append("relationship_count_mismatch")
        if m.get("transition_count") != len(m.get("transitions", [])):
            errs.append("transition_count_mismatch")
    if not rp.exists():
        errs.append("source_health_missing")
    else:
        from ..source_health.report import compute_hash, REPORT_SCHEMA
        r = json.loads(rp.read_text(encoding="utf-8"))
        if r.get("schema") != REPORT_SCHEMA:
            errs.append("source_health_schema_mismatch")
        if r.get("report_hash") != compute_hash(r):
            errs.append("source_health_hash_mismatch")
    return (len(errs) == 0, errs)


def main(argv=None):
    p = argparse.ArgumentParser(prog="volatiai-metadata-publish")
    p.add_argument("--snapshots", type=Path, default=Path("data/graph_snapshot.json"))
    p.add_argument("--out", type=Path, default=Path("data"))
    p.add_argument("--now", default=None,
                   help="ISO8601 UTC; default deterministic from latest snapshot timestamp")
    args = p.parse_args(argv)
    metadata, report = build_metadata_from_snapshots(args.snapshots, generated_at=args.now)
    publish(metadata, report, args.out)
    print(json.dumps({
        "metadata_hash": metadata["metadata_hash"],
        "report_hash": report["report_hash"],
        "relationship_count": metadata["relationship_count"],
        "transition_count": metadata["transition_count"],
        "source_count": report["source_count"],
        "generated_at": metadata["generated_at"],
        "out": str(args.out),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
