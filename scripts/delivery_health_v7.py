"""Read-only VolatiAI delivery health monitor."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "reports/.broadcast-sent.json"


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


def load_state(path=STATE):
    if not path.exists():
        return None

    return json.loads(path.read_text())


def telegram_receipts(state):
    if not isinstance(state, dict):
        return []

    delivered = state.get("delivered", {})
    telegram = delivered.get("telegram", {})

    if not isinstance(telegram, dict):
        return []

    receipts = []

    for event_id, entry in telegram.items():
        if not isinstance(entry, dict):
            continue

        timestamp = parse_time(
            entry.get("acknowledged_at")
        )

        if timestamp is None:
            continue

        receipt = entry.get("receipt", {})

        receipts.append({
            "event_id": event_id,
            "timestamp": timestamp,
            "message_id": (
                receipt.get("message_id")
                if isinstance(receipt, dict)
                else None
            )
        })

    return sorted(
        receipts,
        key=lambda x: x["timestamp"]
    )


def assess(state, now=None, max_age_hours=24):
    now = now or datetime.now(timezone.utc)

    receipts = telegram_receipts(state)

    if not receipts:
        return {
            "status": "unknown",
            "reason": "no_telegram_receipts",
            "last_acknowledgment": None,
            "last_message_id": None
        }

    latest = receipts[-1]
    age = (
        now - latest["timestamp"]
    ).total_seconds() / 3600

    return {
        "status": (
            "healthy"
            if 0 <= age <= max_age_hours
            else "stale"
        ),
        "last_acknowledgment": (
            latest["timestamp"].isoformat()
        ),
        "last_message_id": latest["message_id"],
        "age_hours": round(age, 3),
        "receipt_count": len(receipts)
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=24
    )

    parser.add_argument(
        "--strict",
        action="store_true"
    )

    args = parser.parse_args()

    result = assess(
        load_state(),
        max_age_hours=args.max_age_hours
    )

    print(json.dumps(
        result,
        indent=2,
        sort_keys=True
    ))

    if args.strict and result["status"] != "healthy":
        sys.exit(1)


if __name__ == "__main__":
    main()
