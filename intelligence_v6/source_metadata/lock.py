"""Scoped file locking for deterministic artifact publication."""
from __future__ import annotations
import os, time
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def scoped_lock(lock_path, timeout=10.0, stale_after=300.0):
    lock_path = Path(lock_path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    start = time.time()
    acquired = False
    while time.time() - start < timeout:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, f"pid={os.getpid()}\nts={time.time()}\n".encode())
            os.close(fd)
            acquired = True
            break
        except FileExistsError:
            try:
                if time.time() - lock_path.stat().st_mtime > stale_after:
                    os.unlink(lock_path); continue
            except FileNotFoundError:
                continue
            time.sleep(0.05)
    if not acquired:
        raise TimeoutError(f"could not acquire lock within {timeout}s: {lock_path}")
    try:
        yield
    finally:
        try: os.unlink(lock_path)
        except FileNotFoundError: pass
