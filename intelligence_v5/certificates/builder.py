import copy
import hashlib
import json

from .crypto import (
    verify_signature,
    verify_chain,
)

from .statistics import verify_statistics
from .quality import assess_quality

from intelligence_v5.hardening.graph_audit import (
    audit_graph,
)


def canonical_certificate(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def certificate_id(certificate):
    return hashlib.sha256(
        canonical_certificate(certificate)
    ).hexdigest()


def build_certificate(
    snapshots,
    claim,
    graph,
    edge,
    trusted_keys,
    anchor=None,
):
    signatures = [
        verify_signature(snapshot, trusted_keys)
        for snapshot in snapshots
    ]

    chain = verify_chain(snapshots, anchor)

    integrity_valid = (
        bool(signatures)
        and all(s["verified"] for s in signatures)
        and chain["verified"]
    )

    statistical = verify_statistics(claim)
    graph_audit = audit_graph(graph)
    quality = assess_quality(edge)

    certificate = {
        "schema": "volatiai-verification-certificate-v1",
        "integrity": {
            "status": (
                "verified"
                if integrity_valid
                else "failed"
            ),
            "signatures": signatures,
            "chain": chain,
        },
        "computation": statistical,
        "graph": graph_audit,
        "evidence_quality": quality,
        "relationship": {
            "source": edge.get("source"),
            "target": edge.get("target"),
            "evidence_hash": edge.get("evidence_hash"),
        },
        "fully_verified": (
            integrity_valid
            and statistical["status"] == "reproduced"
            and graph_audit["valid"]
            and quality["status"] == "assessed"
        ),
    }

    certificate["certificate_id"] = certificate_id(
        certificate
    )

    return certificate
