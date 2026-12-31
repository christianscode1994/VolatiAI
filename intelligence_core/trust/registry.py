from datetime import datetime, timezone


def parse_time(value):
    dt = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if dt.tzinfo is None:
        raise ValueError(
            "Timezone required"
        )

    return dt.astimezone(timezone.utc)


def validate_registry(registry):
    if registry.get("version") != 1:
        raise ValueError(
            "Unsupported registry version"
        )

    if not isinstance(
        registry.get("publishers"), dict
    ):
        raise ValueError(
            "Publisher registry missing"
        )

    if not isinstance(
        registry.get("keys"), dict
    ):
        raise ValueError(
            "Key registry missing"
        )

    return True


def key_authorized(
    registry,
    publisher,
    key_id,
    timestamp,
    capability,
):
    validate_registry(registry)

    publisher_record = registry[
        "publishers"
    ].get(publisher)

    if not publisher_record:
        return False

    if capability not in publisher_record.get(
        "capabilities", []
    ):
        return False

    key = registry["keys"].get(key_id)

    if not key:
        return False

    if key.get("publisher") != publisher:
        return False

    published = parse_time(timestamp)

    valid_from = parse_time(
        key["valid_from"]
    )

    valid_until = parse_time(
        key["valid_until"]
    )

    if not (
        valid_from <= published <= valid_until
    ):
        return False

    revoked_at = key.get("revoked_at")

    if revoked_at:
        if published >= parse_time(revoked_at):
            return False

    return True
