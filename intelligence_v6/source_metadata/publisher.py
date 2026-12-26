"""Deterministic metadata publication for source-state artifacts."""
from __future__ import annotations
import argparse, hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from ..source_health.report import build_report, write_atomic, _canonical_json
from ..source_state.loader import load_snapshots, observations_from_snapshot, snapshot_hash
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
                                    "type": "state_transition", "from": prev, "to": o.state})
            prev = o.state
    return transitions

def build_metadata_from_snapshots(snapshot_source, generated_at=None):
    """snapshot_source: directory of *.json files OR single graph_snapshot.json."""
    src = Path(snapshot_source)
    generated_at = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    hashes = []
    obs_by_source = {}
    from_graph = False

    if src.is_file():
        from ..source_state.loader import observations_from_graph_snapshot
        obs_by_source, hashes = observations_from_graph_snapshot(src)
        from_graph = True
    elif src.is_dir():
        snapshots = load_snapshots(src)
        for snap in snapshots:
            hashes.append(snapshot_hash(snap))
            for obs in observations_from_snapshot(snap):
                obs_by_source.setdefault(obs.source_id, []).append(obs)
    else:
        raise FileNotFoundError(f"snapshot source not found: {src}")

    if from_graph:
        report = build_report(obs_by_source, hashes, generated_at,
                              missing_threshold_seconds=10**9)
    else:
        report = build_report(obs_by_source, hashes, generated_at)
    observations = []
    for sid in sorted(obs_by_source):
        for o in obs_by_source[sid]:
            observations.append({"source_id": sid, "timestamp": o.timestamp,
                                 "state": o.state, "detail": o.detail})
    transitions = _build_transitions(obs_by_source)
    relationships = [{"key": s["source_id"], "current_state": s["current_state"],
                      "observation_count": s["observation_count"],
                      "transition_count": s["transition_count"]} for s in report["sources"]]
    availability = {
        "sources_total": len(report["sources"]),
        "sources_currently_healthy": sum(1 for s in report["sources"] if s["current_state"] == "healthy"),
        "sources_currently_failed": sum(1 for s in report["sources"] if s["current_state"] == "failed"),
        "sources_with_transitions": sum(1 for s in report["sources"] if s["transition_count"] > 0),
        "sources_with_repeated_failures": sum(1 for s in report["sources"] if s["repeated_failure"]),
        "sources_with_missing_intervals": sum(1 for s in report["sources"] if s["missing_intervals"]),
    }
    metadata = {
        "schema": METADATA_SCHEMA, "version": METADATA_VERSION, "generated_at": generated_at,
        "relationship_count": len(relationships), "relationships": relationships,
        "observation_count": len(observations), "observations": observations,
        "transition_count": len(transitions), "transitions": transitions,
        "snapshot_hashes": sorted(hashes),
        "availability_metrics": availability, "limitations": LIMITATIONS,
    }
    metadata["metadata_hash"] = compute_metadata_hash(metadata)
    return metadata, report

def publish(metadata, report, out_dir):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    with scoped_lock(out_dir / ".publish.lock"):
        write_atomic(out_dir / "metadata.json", json.dumps(metadata, indent=2, sort_keys=True))
        write_atomic(out_dir / "source_health_report.json", json.dumps(report, indent=2, sort_keys=True))
        from ..source_health.report import render_dashboard_summary
        write_atomic(out_dir / "source_health_dashboard.txt", render_dashboard_summary(report))

def verify_metadata_integrity(metadata_path, report_path):
    mp = Path(metadata_path); rp = Path(report_path)
    errs = []
    if not mp.exists(): errs.append("metadata_missing")
    else:
        m = json.loads(mp.read_text())
        if m.get("schema") != METADATA_SCHEMA: errs.append("metadata_schema_mismatch")
        if m.get("metadata_hash") != compute_metadata_hash(m): errs.append("metadata_hash_mismatch")
        if m.get("relationship_count") != len(m.get("relationships", [])): errs.append("relationship_count_mismatch")
        if m.get("transition_count") != len(m.get("transitions", [])): errs.append("transition_count_mismatch")
    if not rp.exists(): errs.append("source_health_missing")
    else:
        from ..source_health.report import compute_hash, REPORT_SCHEMA
        r = json.loads(rp.read_text())
        if r.get("schema") != REPORT_SCHEMA: errs.append("source_health_schema_mismatch")
        if r.get("report_hash") != compute_hash(r): errs.append("source_health_hash_mismatch")
    return (len(errs) == 0, errs)

def main(argv=None):
    p = argparse.ArgumentParser(prog="volatiai-metadata-publish")
    p.add_argument("--snapshots", type=Path, default=Path("data/snapshots"))
    p.add_argument("--out", type=Path, default=Path("data"))
    p.add_argument("--now", default=None)
    args = p.parse_args(argv)
    metadata, report = build_metadata_from_snapshots(args.snapshots, generated_at=args.now)
    publish(metadata, report, args.out)
    print(json.dumps({
        "metadata_hash": metadata["metadata_hash"], "report_hash": report["report_hash"],
        "relationship_count": metadata["relationship_count"],
        "transition_count": metadata["transition_count"],
        "source_count": report["source_count"], "out": str(args.out),
    }, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    sys.exit(main())
