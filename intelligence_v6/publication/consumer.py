"""Read-only active-release artifact resolver."""

import argparse
import json
from pathlib import Path

from .integrated import resolve


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--destination",
        default="data/v6-publications",
    )

    parser.add_argument(
        "--artifact",
        choices=(
            "metadata.json",
            "source_health_report.json",
            "release_gate_v2_extended.json",
        ),
        required=True,
    )

    args = parser.parse_args()

    path = resolve(
        args.destination,
        args.artifact,
    )

    print(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
