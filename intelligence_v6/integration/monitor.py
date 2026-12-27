"""Concise read-only operational monitoring."""

import argparse
import json
from pathlib import Path

from .audit import audit_files


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--metadata",
        default="data/metadata.json",
    )

    parser.add_argument(
        "--health",
        default="data/source_health_report.json",
    )

    parser.add_argument(
        "--gate",
        default="data/release_gate_v2_extended.json",
    )

    parser.add_argument(
        "--json",
        action="store_true",
    )

    args = parser.parse_args()

    result = audit_files(
        args.metadata,
        args.health,
        args.gate,
    )

    if args.json:
        print(json.dumps(
            result,
            indent=2,
            sort_keys=True,
        ))
    else:
        print("VOLATIAI V6 OPERATIONAL AUDIT")
        print("=" * 35)

        for key in (
            "relationship_count",
            "source_count",
            "snapshot_count",
            "observation_count",
            "transition_count",
            "verified_intelligence_status",
        ):
            print(f"{key}: {result[key]}")

        print(
            "Cross-artifact integrity:",
            "PASS" if result["passed"] else "FAIL",
        )

        for error in result["errors"]:
            print("ERROR:", error)

    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
