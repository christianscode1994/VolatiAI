import argparse
import json
import sys

from .core import (
    canonical,
    compare_graphs,
    contradictions,
    digest,
    discover,
    empirical_forecast,
    investigate
)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    p = argparse.ArgumentParser(
        description="VolatiAI stateless intelligence v4"
    )

    sub = p.add_subparsers(dest="command", required=True)

    d = sub.add_parser("discover")
    d.add_argument("input")
    d.add_argument("--max-lag", type=int, default=5)
    d.add_argument("--min-n", type=int, default=20)

    c = sub.add_parser("compare")
    c.add_argument("previous")
    c.add_argument("current")

    x = sub.add_parser("contradictions")
    x.add_argument("graph")

    f = sub.add_parser("forecast")
    f.add_argument("input")
    f.add_argument("sector")
    f.add_argument("--horizon", type=int, default=1)

    i = sub.add_parser("investigate")
    i.add_argument("graph")
    i.add_argument("sector")
    i.add_argument("--limit", type=int, default=20)

    v = sub.add_parser("verify")
    v.add_argument("input")
    v.add_argument("expected_hash")

    args = p.parse_args()

    if args.command == "discover":
        result = discover(
            load(args.input),
            max_lag=args.max_lag,
            min_n=args.min_n
        )

    elif args.command == "compare":
        result = compare_graphs(
            load(args.previous),
            load(args.current)
        )

    elif args.command == "contradictions":
        result = contradictions(load(args.graph))

    elif args.command == "forecast":
        result = empirical_forecast(
            load(args.input)[args.sector],
            args.horizon
        )

    elif args.command == "investigate":
        result = investigate(
            load(args.graph),
            args.sector,
            args.limit
        )

    elif args.command == "verify":
        actual = digest(load(args.input))
        result = {
            "valid": actual == args.expected_hash,
            "actual": actual
        }
        print(canonical(result))
        if not result["valid"]:
            sys.exit(1)
        return

    print(canonical(result))


if __name__ == "__main__":
    main()
