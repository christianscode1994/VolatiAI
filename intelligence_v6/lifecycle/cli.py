import json
from pathlib import Path

from intelligence_v6.lifecycle.engine import (
    analyze,
)


def main():
    path = Path("data/graph_snapshot.json")

    data = json.loads(path.read_text())

    snapshots = data["snapshots"]

    if isinstance(snapshots, dict):
        snapshots = list(snapshots.values())

    report = analyze(snapshots)

    print(json.dumps(
        report,
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
