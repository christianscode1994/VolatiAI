import argparse
import json
import sys

from .statistics_v6 import create_bundle, verify_bundle


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    p = argparse.ArgumentParser(
        description="VolatiAI statistical verification"
    )

    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("bundle")
    b.add_argument("source_a")
    b.add_argument("source_b")
    b.add_argument("observations_a")
    b.add_argument("observations_b")

    v = sub.add_parser("verify")
    v.add_argument("bundle")

    args = p.parse_args()

    if args.command == "bundle":
        result = create_bundle(
            args.source_a,
            args.source_b,
            load(args.observations_a),
            load(args.observations_b)
        )

    else:
        result = verify_bundle(load(args.bundle))

    print(json.dumps(
        result,
        indent=2,
        sort_keys=True,
        allow_nan=False
    ))

    if args.command == "verify" and not result["valid"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
