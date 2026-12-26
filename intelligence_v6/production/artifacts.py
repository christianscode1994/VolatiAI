import hashlib
import json
from pathlib import Path


ARTIFACTS = [
    "data/graph_snapshot.json",
    "data/graph/evidence_graph.json",
    "data/graph_backtest.json",
    "data/graph_enriched.json",
]


def inspect_artifacts():
    results = []

    for name in ARTIFACTS:
        path = Path(name)

        if not path.exists():
            results.append({
                "path": name,
                "status": "missing",
            })
            continue

        try:
            raw = path.read_bytes()
            obj = json.loads(raw)

            results.append({
                "path": name,
                "status": "readable",
                "sha256": hashlib.sha256(
                    raw
                ).hexdigest(),
                "top_level_type": type(obj).__name__,
                "top_level_keys": (
                    sorted(obj.keys())
                    if isinstance(obj, dict)
                    else []
                ),
            })

        except (OSError, ValueError) as exc:
            results.append({
                "path": name,
                "status": "invalid",
                "reason": str(exc),
            })

    return results


if __name__ == "__main__":
    print(json.dumps(
        inspect_artifacts(),
        indent=2,
    ))
