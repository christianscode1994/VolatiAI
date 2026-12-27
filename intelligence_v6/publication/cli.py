import argparse
import json

from .transaction import (
    active_release,
    publish,
    rollback,
)


def main():
    parser = argparse.ArgumentParser()

    sub = parser.add_subparsers(
        dest="command",
        required=True,
    )

    p = sub.add_parser("publish")
    p.add_argument("--candidate", required=True)
    p.add_argument("--destination", required=True)

    a = sub.add_parser("active")
    a.add_argument("--destination", required=True)

    r = sub.add_parser("rollback")
    r.add_argument("--destination", required=True)
    r.add_argument("--release-id", required=True)

    args = parser.parse_args()

    if args.command == "publish":
        print(json.dumps({
            "release_id": publish(
                args.candidate,
                args.destination,
            )
        }))

    elif args.command == "active":
        print(active_release(args.destination))

    elif args.command == "rollback":
        rollback(
            args.destination,
            args.release_id,
        )
        print("Rollback complete")


if __name__ == "__main__":
    main()
