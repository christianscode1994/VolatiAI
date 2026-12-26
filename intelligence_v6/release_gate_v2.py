import json

from intelligence_v6.production.resolver_v2 import (
    resolve,
)


def evaluate():
    report = resolve()

    semantic_allowed = report[
        "semantic_publication_allowed"
    ]

    verified_allowed = report[
        "verified_publication_allowed"
    ]

    return {
        "schema": "volatiai-release-gate-v2",
        "semantic": {
            "status": (
                "PASS"
                if semantic_allowed
                else "BLOCKED"
            ),
            "publication_allowed": semantic_allowed,
        },
        "verified_intelligence": {
            "status": (
                "PASS"
                if verified_allowed
                else "INCOMPLETE"
            ),
            "publication_allowed": verified_allowed,
        },
        "metadata_hash":
            report["metadata"]["index_hash"],
        "historical_snapshot_count":
            report["historical_snapshot_count"],
        "verified_relationship_count":
            report["verified_relationship_count"],
    }


def main():
    print(json.dumps(
        evaluate(),
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
