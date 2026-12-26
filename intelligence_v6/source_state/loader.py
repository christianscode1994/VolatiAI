"""Glue: load historical snapshots into source-health observations.
Defensive about field names since snapshot schema is owned by engine.py."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from ..source_health.models import Observation
from ..source_health.report import _canonical_json

def load_snapshots(snapshot_dir: Path) -> list:
    snapshot_dir = Path(snapshot_dir)
    if not snapshot_dir.exists():
        return []
    out = []
    for p in sorted(snapshot_dir.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        data["_path"] = str(p)
        out.append(data)
    return out

def snapshot_hash(snapshot: dict) -> str:
    for key in ("hash", "snapshot_hash", "sha256", "digest"):
        v = snapshot.get(key)
        if isinstance(v, str) and v:
            return v
    content = {k: v for k, v in snapshot.items() if k != "_path"}
    return hashlib.sha256(_canonical_json(content).encode()).hexdigest()

def _timestamp_of(snapshot: dict) -> str:
    for key in ("timestamp", "generated_at", "created_at", "updated_at", "date"):
        v = snapshot.get(key)
        if isinstance(v, str) and v:
            return v
    return "1970-01-01T00:00:00Z"

def _iter_items(snapshot: dict):
    for key in ("sources", "edges", "observations", "items", "records"):
        c = snapshot.get(key)
        if isinstance(c, list):
            for item in c:
                if isinstance(item, dict):
                    yield item
        elif isinstance(c, dict):
            for sid, payload in c.items():
                if isinstance(payload, dict):
                    merged = dict(payload)
                    merged.setdefault("source_id", sid)
                    yield merged

def observations_from_snapshot(snapshot: dict) -> list:
    ts = _timestamp_of(snapshot)
    out = []
    for item in _iter_items(snapshot):
        sid = item.get("source_id") or item.get("source") or item.get("id") or item.get("key")
        if not sid:
            continue
        state = str(item.get("health") or item.get("state") or item.get("status") or "unknown").lower()
        if state not in ("healthy", "failed", "unknown"):
            state = "unknown"
        out.append(Observation(
            timestamp=item.get("timestamp") or ts,
            state=state, detail=str(item.get("detail", "")), source_id=str(sid),
        ))
    return out
