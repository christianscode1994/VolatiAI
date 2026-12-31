from pathlib import Path
from hashlib import sha256
import json


ROOTS = (
    "intelligence_v7",
    "graph",
    "data",
    "config",
    "schemas",
    "reports",
)


def discover(root):
    root = Path(root)
    records = []

    for directory in ROOTS:
        base = root / directory

        if not base.exists():
            continue

        for path in sorted(base.rglob("*.json")):
            if not path.is_file():
                continue

            if "node_modules" in path.parts:
                continue

            raw = path.read_bytes()

            try:
                parsed = json.loads(raw)
            except (UnicodeError, ValueError):
                continue

            if isinstance(parsed, dict):
                fields = sorted(parsed.keys())
                kind = "object"
            elif isinstance(parsed, list):
                fields = []
                kind = "array"
            else:
                fields = []
                kind = type(parsed).__name__

            records.append({
                "path": str(
                    path.relative_to(root)
                ),
                "sha256": sha256(
                    raw
                ).hexdigest(),
                "kind": kind,
                "fields": fields,
            })

    return records
