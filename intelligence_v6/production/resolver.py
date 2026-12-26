import hashlib
import json
from pathlib import Path

from intelligence_v5.certificates.crypto import (
    verify_signature,
    verify_chain,
)

from intelligence_v6.production.reproduction import (
    reproduce_claim,
)


GRAPH_PATH = Path("data/graph/evidence_graph.json")
SNAPSHOT_PATH = Path("data/graph_snapshot.json")


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def load_json(path):
    return json.loads(Path(path).read_text())


def discover_snapshots(data):
    snapshots = data.get("snapshots", [])

    if isinstance(snapshots, list):
        return [
            item for item in snapshots
            if isinstance(item, dict)
        ]

    if isinstance(snapshots, dict):
        return [
            item for item in snapshots.values()
            if isinstance(item, dict)
        ]

    return []


def discover_edges(data):
    edges = data.get("edges", [])

    if not isinstance(edges, list):
        return []

    return [
        edge for edge in edges
        if isinstance(edge, dict)
    ]


def evidence_reference(edge):
    for field in (
        "evidence_hash",
        "evidence_id",
        "claim_hash",
    ):
        value = edge.get(field)

        if isinstance(value, str) and value:
            return value

    return None


def snapshot_reference(snapshot):
    for field in (
        "claim_hash",
        "evidence_hash",
        "evidence_id",
    ):
        value = snapshot.get(field)

        if isinstance(value, str) and value:
            return value

    return None


def extract_claim(snapshot):
    claim = snapshot.get("claim")

    if isinstance(claim, dict):
        return claim

    if isinstance(snapshot.get("observations"), dict):
        return snapshot

    return None


def resolve(
    trusted_keys=None,
    graph_path=GRAPH_PATH,
    snapshot_path=SNAPSHOT_PATH,
):
    trusted_keys = trusted_keys or {}

    graph = load_json(graph_path)
    snapshot_data = load_json(snapshot_path)

    edges = discover_edges(graph)
    snapshots = discover_snapshots(snapshot_data)

    index = {}

    for snapshot in snapshots:
        reference = snapshot_reference(snapshot)

        if reference:
            index.setdefault(
                reference,
                [],
            ).append(snapshot)

    certificates = []
    vetoes = []

    for edge_index, edge in enumerate(edges):
        reference = evidence_reference(edge)

        if not reference:
            vetoes.append({
                "edge_index": edge_index,
                "reason": "missing_evidence_reference",
            })
            continue

        matches = index.get(reference, [])

        if len(matches) != 1:
            vetoes.append({
                "edge_index": edge_index,
                "reference": reference,
                "reason": (
                    "missing_snapshot"
                    if not matches
                    else "ambiguous_snapshot"
                ),
            })
            continue

        snapshot = matches[0]
        claim = extract_claim(snapshot)

        if claim is None:
            vetoes.append({
                "edge_index": edge_index,
                "reference": reference,
                "reason": "missing_observations",
            })
            continue

        signature = verify_signature(
            snapshot,
            trusted_keys,
        )

        if not signature.get("verified"):
            vetoes.append({
                "edge_index": edge_index,
                "reference": reference,
                "reason": "signature_unverified",
                "details": signature,
            })
            continue

        statistical = reproduce_claim(claim)

        if statistical.get("status") != "reproduced":
            vetoes.append({
                "edge_index": edge_index,
                "reference": reference,
                "reason": "statistics_not_reproduced",
                "details": statistical,
            })
            continue

        certificate = {
            "schema": "volatiai-v6-evidence-certificate-v1",
            "edge_index": edge_index,
            "evidence_reference": reference,
            "snapshot_hash": digest(snapshot),
            "edge_hash": digest(edge),
            "signature": signature,
            "statistics": statistical,
            "causality_established": False,
        }

        certificate["certificate_id"] = digest(
            certificate
        )

        certificates.append(certificate)

    chain = (
        verify_chain(snapshots)
        if snapshots
        else {
            "verified": False,
            "reason": "no_snapshots",
        }
    )

    if not chain.get("verified"):
        vetoes.append({
            "reason": "snapshot_chain_unverified",
            "details": chain,
        })

    report = {
        "schema": "volatiai-v6-resolver-report-v1",
        "graph_hash": digest(graph),
        "snapshot_collection_hash": digest(
            snapshot_data
        ),
        "edge_count": len(edges),
        "snapshot_count": len(snapshots),
        "certificates": certificates,
        "vetoes": vetoes,
        "publication_allowed": (
            bool(edges)
            and len(certificates) == len(edges)
            and not vetoes
        ),
    }

    report["report_hash"] = digest(report)

    return report


def main():
    report = resolve()

    print(json.dumps(
        report,
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
