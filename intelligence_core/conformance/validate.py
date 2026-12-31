from collections import Counter


def validate_inventory(records):
    failures = []

    paths = [
        record["path"]
        for record in records
    ]

    duplicates = [
        path
        for path, count
        in Counter(paths).items()
        if count > 1
    ]

    if duplicates:
        failures.append({
            "code": "duplicate_paths",
            "paths": duplicates,
        })

    for record in records:
        if len(record["sha256"]) != 64:
            failures.append({
                "code": "invalid_hash",
                "path": record["path"],
            })

    return failures


def compare_inventories(reference, candidate):
    old = {
        item["path"]: item
        for item in reference
    }

    new = {
        item["path"]: item
        for item in candidate
    }

    removed = sorted(
        set(old) - set(new)
    )

    added = sorted(
        set(new) - set(old)
    )

    changed = sorted(
        path
        for path in set(old) & set(new)
        if old[path]["sha256"]
        != new[path]["sha256"]
    )

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
    }
