"""Stateless rollback protection for signed registries.

A signed registry proves integrity, not freshness. A verifier accepts an
externally supplied minimum checkpoint (version + hash) and refuses any
registry below it. No database required.
"""
from __future__ import annotations
import json, pathlib
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Checkpoint:
    version: int
    registry_hash: str


def load_checkpoint(path: str | pathlib.Path) -> Checkpoint:
    d = json.loads(pathlib.Path(path).read_text())
    return Checkpoint(version=int(d["version"]), registry_hash=str(d["registry_hash"]))


def verify_no_rollback(registry: dict, checkpoint: Optional[Checkpoint]) -> None:
    """Raise if the registry is older than the trusted checkpoint.

    If checkpoint is None, no freshness guarantee is made (caller must decide
    whether that is acceptable; production callers should pass a checkpoint).
    """
    if checkpoint is None:
        return
    v = int(registry.get("version", -1))
    if v < checkpoint.version:
        raise ValueError(
            f"registry rollback: version {v} < trusted checkpoint {checkpoint.version}"
        )
