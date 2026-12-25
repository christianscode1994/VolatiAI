import argparse
import json

from .advanced import (
    coverage,
    evidence_bundle,
    investigate,
    lifecycle,
    load_graph,
    load_json,
    tools_manifest,
    validate_graph,
    verify_bundle
)


def main():
    p = argparse.ArgumentParser(
        description="VolatiAI evidence and graph intelligence"
    )

    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("validate")
    sub.add_parser("coverage")
    sub.add_parser("tools")

    i = sub.add_parser("investigate")
    i.add_argument("sector")
    i.add_argument("--limit", type=int, default=20)

    e = sub.add_parser("evidence")
    e.add_argument("sector_a")
    e.add_argument("sector_b")

    v = sub.add_parser("verify")
    v.add_argument("bundle")

    c = sub.add_parser("compare")
    c.add_argument("previous")
    c.add_argument("current")

    args = p.parse_args()
    graph = load_graph()

    if args.command == "validate":
        result = validate_graph(graph)

    elif args.command == "coverage":
        result = coverage(graph)

    elif args.command == "tools":
        result = tools_manifest()

    elif args.command == "investigate":
        result = investigate(
            graph, args.sector, args.limit
        )

    elif args.command == "evidence":
        matches = [
            e for e in graph["edges"]
            if {e["a"], e["b"]}
            == {args.sector_a, args.sector_b}
        ]

        if not matches:
            raise SystemExit("Relationship not found")

        result = evidence_bundle(matches[0], graph)

    elif args.command == "verify":
        result = verify_bundle(
            load_json(args.bundle), graph
        )

    elif args.command == "compare":
        result = lifecycle(
            load_json(args.previous),
            load_json(args.current)
        )

    print(json.dumps(
        result,
        indent=2,
        sort_keys=True,
        allow_nan=False
    ))

    if args.command == "verify" and not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
