import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

import fcntl


@contextmanager
def publication_lock(lock_path):
    path = Path(lock_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "a+b") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)

        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def atomic_publish(payload, destination):
    destination = Path(destination)
    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    new_hash = hashlib.sha256(encoded).hexdigest()

    if destination.exists():
        existing = destination.read_bytes()

        if existing == encoded:
            return {
                "status": "unchanged",
                "hash": new_hash,
            }

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())

        os.replace(temporary, destination)

        return {
            "status": "published",
            "hash": new_hash,
        }

    finally:
        if temporary and temporary.exists():
            temporary.unlink()
