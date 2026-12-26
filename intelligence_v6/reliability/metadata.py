import datetime
import hashlib
import json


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


def validate_metadata(metadata):
    errors = []

    if not isinstance(metadata, dict):
        return ["invalid_metadata"]

    required = [
        "schema",
        "snapshot_hash",
        "analysis_version",
        "methodology",
        "created_at",
    ]

    for field in required:
        if not metadata.get(field):
            errors.append(f"missing_{field}")

    timestamp = metadata.get("created_at")

    if timestamp:
        try:
            parsed = datetime.datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

            if parsed.tzinfo is None:
                errors.append("timestamp_missing_timezone")

        except (ValueError, AttributeError):
            errors.append("invalid_timestamp")

    return sorted(set(errors))
