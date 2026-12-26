import hashlib
import json

from intelligence_v5.certificates.crypto import (
    verify_signature,
)

from intelligence_v6.production.binding import (
    verify_binding,
)

from intelligence_v6.production.reproduction import (
    reproduce_claim,
)

from intelligence_v6.production.robustness import (
    assess_robustness,
)


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def verify_relationship(
    snapshot,
    claim,
    edge,
    trusted_keys,
):
    signature = verify_signature(
        snapshot,
        trusted_keys,
    )

    binding = verify_binding(
        snapshot,
        claim,
        edge,
    )

    statistics = reproduce_claim(claim)

    robustness = assess_robustness(claim)

    verified = (
        signature.get("verified") is True
        and binding.get("verified") is True
        and statistics.get("status") == "reproduced"
    )

    report = {
        "schema": "volatiai-v6-verification-v1",
        "signature": signature,
        "binding": binding,
        "statistics": statistics,
        "robustness": robustness,
        "integrity_verified": verified,
        "statistical_robustness_verified": False,
        "causality_established": False,
        "publication_ready": False,
    }

    report["verification_hash"] = hashlib.sha256(
        canonical(report)
    ).hexdigest()

    return report
