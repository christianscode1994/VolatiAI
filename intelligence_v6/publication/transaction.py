"""Transactional publication of verified V6 artifacts.

Immutable release directories + atomic active pointer.
"""

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path
from contextlib import contextmanager

from intelligence_v6.integration.audit import audit_files


ARTIFACTS = (
    "metadata.json",
    "source_health_report.json",
    "release_gate_v2_extended.json",
)


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def scoped_lock(root):
    import fcntl

    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)

    lock_path = root / ".publication.flock"

    with open(lock_path, "a+b") as handle:
        try:
            fcntl.flock(
                handle.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB,
            )
        except BlockingIOError:
            raise RuntimeError(
                "Publication already in progress"
            )

        try:
            yield
        finally:
            fcntl.flock(
                handle.fileno(),
                fcntl.LOCK_UN,
            )


def validate_candidate(candidate):
    candidate = Path(candidate)

    for name in ARTIFACTS:
        if not (candidate / name).is_file():
            raise ValueError(f"Missing artifact: {name}")

    result = audit_files(
        candidate / ARTIFACTS[0],
        candidate / ARTIFACTS[1],
        candidate / ARTIFACTS[2],
    )

    if not result["passed"]:
        raise ValueError(
            f"Candidate integrity failure: {result['errors']}"
        )

    return result


def manifest(candidate):
    files = {}

    for name in ARTIFACTS:
        data = (candidate / name).read_bytes()
        files[name] = sha256(data)

    result = {
        "schema": "volatiai.v6.release-manifest.v1",
        "artifacts": files,
    }

    result["release_id"] = sha256(canonical(result))

    return result


def recover_abandoned_staging(destination):
    """Remove abandoned candidate staging directories.

    Caller must hold the publication lock.
    """

    releases = Path(destination) / "releases"

    if not releases.exists():
        return 0

    removed = 0

    for entry in releases.iterdir():
        if (
            entry.is_dir()
            and entry.name.startswith(".candidate-")
            and not entry.is_symlink()
        ):
            shutil.rmtree(entry)
            removed += 1

    return removed


def publish(candidate, destination):
    candidate = Path(candidate)
    destination = Path(destination)

    destination.mkdir(parents=True, exist_ok=True)

    with scoped_lock(destination):
        recover_abandoned_staging(destination)
        validate_candidate(candidate)

        from .security import verify_release_baseline
        verify_release_baseline(candidate)

        release_manifest = manifest(candidate)
        release_id = release_manifest["release_id"]

        releases = destination / "releases"
        releases.mkdir(exist_ok=True)

        target = releases / release_id

        if not target.exists():
            staging = Path(tempfile.mkdtemp(
                prefix=".candidate-",
                dir=releases,
            ))

            try:
                for name in ARTIFACTS:
                    shutil.copy2(
                        candidate / name,
                        staging / name,
                    )

                (staging / "manifest.json").write_bytes(
                    canonical(release_manifest) + b"\n"
                )

                validate_candidate(staging)
                verify_release_baseline(staging)

                os.replace(staging, target)

            finally:
                if staging.exists():
                    shutil.rmtree(staging)

        validate_candidate(target)
        verify_release_baseline(target)

        pointer = destination / "active.json"

        fd, temporary = tempfile.mkstemp(
            prefix=".active-",
            dir=destination,
        )

        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(canonical({
                    "release_id": release_id,
                }) + b"\n")

                stream.flush()
                os.fsync(stream.fileno())

            if os.environ.get(
                "VOLATIAI_V6_TEST_CRASH_BEFORE_ACTIVATION"
            ) == "1":
                os._exit(91)

            os.replace(temporary, pointer)

        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

        return release_id


def active_release(destination):
    destination = Path(destination)

    pointer = json.loads(
        (destination / "active.json").read_text()
    )

    release_id = pointer["release_id"]

    if (
        not isinstance(release_id, str)
        or len(release_id) != 64
        or any(c not in "0123456789abcdef" for c in release_id)
    ):
        raise ValueError("Invalid release identifier")

    release = destination / "releases" / release_id

    validate_candidate(release)

    expected = manifest(release)

    stored = json.loads(
        (release / "manifest.json").read_text()
    )

    if expected != stored:
        raise ValueError("Release manifest mismatch")

    return release


def rollback(destination, release_id):
    destination = Path(destination)

    if (
        not isinstance(release_id, str)
        or len(release_id) != 64
        or any(c not in "0123456789abcdef" for c in release_id)
    ):
        raise ValueError("Invalid release identifier")

    with scoped_lock(destination):
        release = destination / "releases" / release_id

        validate_candidate(release)

        from .security import verify_release_baseline
        verify_release_baseline(release)

        expected = manifest(release)

        stored = json.loads(
            (release / "manifest.json").read_text()
        )

        if expected != stored:
            raise ValueError("Release manifest mismatch")

        pointer = destination / "active.json"

        fd, temporary = tempfile.mkstemp(
            prefix=".rollback-",
            dir=destination,
        )

        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(canonical({
                    "release_id": release_id,
                }) + b"\n")

                stream.flush()
                os.fsync(stream.fileno())

            os.replace(temporary, pointer)

        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
