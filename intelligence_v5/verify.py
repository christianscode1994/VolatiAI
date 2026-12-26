import hashlib
import json
import math


def canonical_json(data):
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False
    ).encode("utf-8")


def content_hash(data):
    return hashlib.sha256(canonical_json(data)).hexdigest()


def verify_evidence(evidence):
    required = [
        "source",
        "observations",
        "method",
        "result",
        "hash"
    ]

    for field in required:
        if field not in evidence:
            raise ValueError(f"Missing field: {field}")

    payload = {
        key: value
        for key, value in evidence.items()
        if key != "hash"
    }

    expected = content_hash(payload)

    return {
        "integrity_valid": expected == evidence["hash"],
        "expected_hash": expected,
        "provided_hash": evidence["hash"],
        "statistical_reproduction": "not_performed"
    }
