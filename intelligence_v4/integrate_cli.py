import argparse
import json

from .integration import (
    artifact_summary,
    investigate_sector,
    summarize_all,
)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(
        dest="command",
        required=True
    )

    sub.add_parser("summary")

    a = sub.add_parser("artifact")
    a.add_argument("name")

    i = sub.add_parser("investigate")
    i.add_argument("sector")
    i.add_argument("--limit", type=int, default=20)

    args = parser.parse_args()

    if args.command == "summary":
        result = summarize_all()

    elif args.command == "artifact":
        result = artifact_summary(args.name)

    else:
        result = investigate_sector(
            args.sector,
            args.limit
        )

    print(json.dumps(
        result,
        indent=2,
        sort_keys=True,
        allow_nan=False
    ))


if __name__ == "__main__":
    main()
