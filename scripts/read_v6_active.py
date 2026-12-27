#!/usr/bin/env python3
"""Read verified active V6 release artifacts."""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from intelligence_v6.publication.resolver import (
    load_artifact,
)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "artifact",
        choices=[
            "metadata.json",
            "source_health_report.json",
            "release_gate_v2_extended.json",
        ],
    )

    parser.add_argument(
        "--destination",
        default="data/v6-publications",
    )

    args = parser.parse_args()

    result = load_artifact(
        args.artifact,
        args.destination,
    )

    print(json.dumps(
        result,
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
