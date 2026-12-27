import json
from pathlib import Path

from intelligence_v6.source_state.engine import (
    analyze,
)


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--legacy", action="store_true")
    parser.add_argument(
        "--destination",
        default="data/v6-publications",
    )

    args = parser.parse_args()

    if not args.legacy:
        from intelligence_v6.consumers.gateway import load

        metadata = load(
            "metadata",
            destination=args.destination,
        )

        print(json.dumps({
            "schema": "volatiai.source-state.active.v1",
            "relationship_count":
                metadata["relationship_count"],
            "observation_count":
                metadata["observation_count"],
            "transition_count":
                metadata["transition_count"],
            "snapshot_count":
                len(metadata["snapshot_hashes"]),
        }, indent=2, sort_keys=True))

        return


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
