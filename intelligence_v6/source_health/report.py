"""Deterministic report building, hashing, atomic writes, dashboard rendering."""
from __future__ import annotations
import hashlib, json, os, tempfile
from datetime import datetime
from pathlib import Path

REPORT_SCHEMA = "volatiai-source-health-v1"
DEFAULT_LIMITATIONS = [
    "Source health describes collection status, not data truth.",
    "Failure duration is bounded by observation cadence.",
    "Missing intervals use a 6-hour gap threshold by default.",
    "A deterministic report hash is not a cryptographic signature.",
    "Source-health success never substitutes for evidence verification.",
]


def _canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_hash(report: dict) -> str:
    payload = {k: v for k, v in report.items() if k != "report_hash"}
    return hashlib.sha256(_canonical_json(payload).encode()).hexdigest()


def operational_summary(summaries: list) -> dict:
    return {
        "currently_failed": sorted(s["source_id"] for s in summaries if s["current_state"] == "failed"),
        "repeated_failures": sorted(s["source_id"] for s in summaries if s["repeated_failure"]),
        "recently_recovered": sorted(s["source_id"] for s in summaries
                                     if s["recovery_count"] > 0 and s["current_state"] == "healthy"),
        "mixed_observations": sorted(s["source_id"] for s in summaries if s["mixed_observations"]),
        "with_missing_intervals": sorted(s["source_id"] for s in summaries if s["missing_intervals"]),
    }


def build_report(observations_by_source, snapshot_hashes, generated_at,
                 limitations=None, missing_threshold_seconds=6 * 3600,
                 snapshot_trend=None):
    from .analyzer import analyze_source
    now = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    summaries = []
    for sid in sorted(observations_by_source):
        summaries.append(analyze_source(
            sid, observations_by_source[sid], now=now,
            missing_threshold_seconds=missing_threshold_seconds,
        ).to_dict())
    report = {
        "schema": REPORT_SCHEMA,
        "generated_at": generated_at,
        "snapshot_count": len(snapshot_hashes),
        "snapshot_hashes": sorted(snapshot_hashes),
        "source_count": len(summaries),
        "sources": summaries,
        "operational_summary": operational_summary(summaries),
        "snapshot_trend": snapshot_trend or [],
        "limitations": limitations or DEFAULT_LIMITATIONS,
    }
    report["report_hash"] = compute_hash(report)
    return report


def write_atomic(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, path)
    except Exception:
        try: os.unlink(tmp)
        except OSError: pass
        raise


def _fmt_duration(seconds) -> str:
    if seconds is None or seconds == 0:
        return "0s"
    s = float(seconds)
    if s < 60:
        return f"{s:.0f}s"
    if s < 3600:
        return f"{s/60:.1f}m"
    if s < 86400:
        return f"{s/3600:.1f}h"
    return f"{s/86400:.2f}d"


def _fleet_summary_line(sources: list) -> str:
    total = len(sources)
    if total == 0:
        return "Fleet: no sources"
    healthy = sum(1 for s in sources if s.get("current_state") == "healthy")
    failed = sum(1 for s in sources if s.get("current_state") == "failed")
    pct = 100.0 * failed / total if total else 0.0
    return f"Fleet: {total} sources, {healthy} healthy, {failed} failed ({pct:.1f}% failure rate)"


def render_dashboard_summary(report, max_items=20) -> str:
    s = report.get("operational_summary", {})
    sources = report.get("sources", []) or []
    trend = report.get("snapshot_trend", []) or []

    lines = [
        "=== VOLATIAI SOURCE-HEALTH DASHBOARD ===",
        f"Schema:       {report.get('schema')}",
        f"Generated:    {report.get('generated_at')}",
        f"Report hash:  {report.get('report_hash')}",
        f"Sources:      {report.get('source_count')}",
        f"Snapshots:    {report.get('snapshot_count')}",
        "",
        _fleet_summary_line(sources),
        "",
    ]

    for key, label in [
        ("currently_failed", "Currently failed"),
        ("repeated_failures", "Repeated failures"),
        ("recently_recovered", "Recently recovered"),
        ("mixed_observations", "Mixed observations"),
        ("with_missing_intervals", "With missing intervals"),
    ]:
        items = s.get(key, [])
        lines.append(f"{label}: {len(items)}")
        for item in items[:max_items]:
            lines.append(f"  - {item}")
        if len(items) > max_items:
            lines.append(f"  ... {len(items) - max_items} more")
        lines.append("")

    # Duration: currently failing
    currently_failing = [x for x in sources if x.get("current_state") == "failed"]
    currently_failing.sort(key=lambda x: -(x.get("current_failure_duration_seconds") or 0))
    if currently_failing:
        lines.append("Longest current failures:")
        for src in currently_failing[:10]:
            dur = _fmt_duration(src.get("current_failure_duration_seconds"))
            lines.append(f"  - {src.get('source_id')}: {dur}")
        lines.append("")

    # Duration: longest historical
    longest_hist = sorted(
        sources,
        key=lambda x: -(x.get("longest_failure_duration_seconds") or 0),
    )[:5]
    longest_hist = [x for x in longest_hist if (x.get("longest_failure_duration_seconds") or 0) > 0]
    if longest_hist:
        lines.append("Longest historical failure durations (top 5):")
        for src in longest_hist:
            dur = _fmt_duration(src.get("longest_failure_duration_seconds"))
            lines.append(f"  - {src.get('source_id')}: {dur}")
        lines.append("")

    # Fleet mean failure duration
    with_failure = [x for x in sources if (x.get("mean_failure_duration_seconds") or 0) > 0]
    if with_failure:
        mean = sum(x["mean_failure_duration_seconds"] for x in with_failure) / len(with_failure)
        lines.append(f"Fleet mean failure duration: {_fmt_duration(mean)} "
                     f"({len(with_failure)} sources had at least one failure)")
        lines.append("")

    # Trend
    if trend:
        lines.append("Snapshot trend (newest first):")
        for entry in sorted(trend, key=lambda x: x.get("timestamp", ""), reverse=True)[:10]:
            ts = entry.get("timestamp", "?")
            lines.append(f"  {ts}: {entry.get('healthy', 0)} healthy / "
                         f"{entry.get('failed', 0)} failed / "
                         f"{entry.get('total', 0)} total")
        lines.append("")

    return "\n".join(lines)
