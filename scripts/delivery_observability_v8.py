"""VolatiAI v8: read-only broadcast observability."""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "reports/.broadcast-sent.json"
CONFIG = ROOT / "config/broadcast-v7.json"


def parse_time(value):
    if not isinstance(value, str):
        return None

    try:
        dt = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if dt.tzinfo is None:
            return None

        return dt.astimezone(timezone.utc)

    except ValueError:
        return None


def read_json(path):
    if not path.exists():
        return None

    return json.loads(path.read_text())


def github_runs(limit=30):
    fields = (
        "databaseId,status,conclusion,"
        "createdAt,startedAt,updatedAt,url"
    )

    result = subprocess.run(
        [
            "gh", "run", "list",
            "--workflow", "signal_broadcast.yml",
            "--limit", str(limit),
            "--json", fields
        ],
        capture_output=True,
        text=True,
        timeout=30
    )

    if result.returncode != 0:
        raise RuntimeError(
            "GitHub Actions query failed: " +
            result.stderr.strip()[:300]
        )

    return json.loads(result.stdout)


def analyze_runs(runs, now, max_age_hours=3):
    if not runs:
        return {
            "status": "unknown",
            "reason": "no_workflow_runs"
        }

    ordered = sorted(
        runs,
        key=lambda r: (
            r.get("createdAt") or ""
        ),
        reverse=True
    )

    latest = ordered[0]

    failures = [
        r for r in ordered
        if r.get("conclusion") == "failure"
    ]

    successes = [
        r for r in ordered
        if r.get("conclusion") == "success"
    ]

    consecutive = 0

    for run in ordered:
        if run.get("conclusion") == "failure":
            consecutive += 1
        else:
            break

    started = parse_time(
        latest.get("startedAt") or
        latest.get("createdAt")
    )

    age = (
        (now-started).total_seconds()/3600
        if started else None
    )

    return {
        "status": (
            "failed"
            if consecutive > 0
            else "healthy"
            if age is not None
            and 0 <= age <= max_age_hours
            else "stale"
        ),
        "latest_run": latest,
        "latest_failed_run": (
            failures[0] if failures else None
        ),
        "last_successful_run": (
            successes[0] if successes else None
        ),
        "consecutive_failures": consecutive,
        "latest_run_age_hours": (
            round(age, 3)
            if age is not None else None
        )
    }


def telegram_receipts(state):
    if not isinstance(state, dict):
        return []

    delivered = state.get("delivered", {})
    telegram = delivered.get("telegram", {})

    if not isinstance(telegram, dict):
        return []

    result = []

    for event_id, record in telegram.items():
        if not isinstance(record, dict):
            continue

        timestamp = parse_time(
            record.get("acknowledged_at")
        )

        receipt = record.get("receipt", {})

        if timestamp and isinstance(receipt, dict):
            result.append({
                "event_id": event_id,
                "timestamp": timestamp,
                "message_id": receipt.get("message_id")
            })

    return result


def delivery_status(state, now, max_age_hours=24):
    receipts = telegram_receipts(state)

    if not receipts:
        return {
            "status": "unknown",
            "reason": "no_telegram_receipts",
            "last_acknowledgment": None,
            "last_message_id": None
        }

    latest = max(
        receipts,
        key=lambda r: r["timestamp"]
    )

    age = (
        now-latest["timestamp"]
    ).total_seconds()/3600

    return {
        "status": (
            "healthy"
            if 0 <= age <= max_age_hours
            else "stale"
        ),
        "last_acknowledgment":
            latest["timestamp"].isoformat(),
        "last_message_id": latest["message_id"],
        "age_hours": round(age, 3),
        "receipt_count": len(receipts)
    }


def classify(workflow, delivery, pending_count=None):
    if workflow["status"] == "failed":
        return "failed"

    if workflow["status"] in ("unknown", "stale"):
        return "unknown"

    if pending_count is None:
        return "unknown"

    if pending_count == 0:
        return "quiet"

    if delivery["status"] == "healthy":
        return "healthy"

    if delivery["status"] == "stale":
        return "degraded"

    return "unknown"


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--strict", action="store_true"
    )

    parser.add_argument(
        "--pending-count",
        type=int,
        default=None,
        help="Verified eligible undelivered event count"
    )

    args = parser.parse_args()

    now = datetime.now(timezone.utc)

    try:
        runs = github_runs()
        workflow = analyze_runs(runs, now)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        workflow = {
            "status": "unknown",
            "reason": str(e)
        }

    delivery = delivery_status(
        read_json(STATE), now
    )

    status = classify(
        workflow,
        delivery,
        args.pending_count
    )

    result = {
        "schema": "volatiai.delivery-observability.v8",
        "checked_at": now.isoformat(),
        "status": status,
        "workflow": workflow,
        "telegram": delivery,
        "pending_count": args.pending_count,
        "limitations": [
            "Pending count must be independently verified",
            "Workflow success does not prove Telegram delivery",
            "Missing receipts do not prove delivery failure"
        ]
    }

    print(json.dumps(
        result,
        indent=2,
        default=str,
        sort_keys=True
    ))

    if args.strict and status not in (
        "healthy", "quiet"
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
