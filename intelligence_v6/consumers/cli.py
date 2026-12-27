import argparse
import json

from .gateway import load


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "artifact",
        choices=("metadata", "health", "gate"),
    )

    parser.add_argument(
        "--destination",
        default="data/v6-publications",
    )

    parser.add_argument(
        "--legacy",
        action="store_true",
    )

    args = parser.parse_args()

    result = load(
        args.artifact,
        destination=args.destination,
        legacy=args.legacy,
    )

    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
