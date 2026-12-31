import argparse
import json
from pathlib import Path

from .verify import verify_attestation


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--artifact",
        required=True,
    )

    parser.add_argument(
        "--attestation",
        required=True,
    )

    parser.add_argument(
        "--registry",
        required=True,
    )

    args = parser.parse_args()

    artifact = Path(
        args.artifact
    ).read_bytes()

    attestation = json.loads(
        Path(
            args.attestation
        ).read_text()
    )

    registry = json.loads(
        Path(
            args.registry
        ).read_text()
    )

    result = verify_attestation(
        artifact,
        attestation,
        registry,
    )

    print(json.dumps(
        result,
        indent=2,
    ))


if __name__ == "__main__":
    main()
