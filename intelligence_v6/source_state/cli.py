import json
from pathlib import Path

from intelligence_v6.source_state.engine import (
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
        {
            "schema": report["schema"],
            "snapshot_count":
                report["snapshot_count"],
            "relationship_count":
                report["relationship_count"],
            "report_hash":
                report["report_hash"],
            "transitions": [
                {
                    "source_id": item["source_id"],
                    "events": item["events"],
                }
                for item in report["relationships"]
                if len(item["events"]) > 1
            ][:20],
        },
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
