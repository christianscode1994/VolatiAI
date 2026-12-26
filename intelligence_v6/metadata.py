import hashlib
import json

from intelligence_v6.schema import (
    SCHEMA_VERSION,
    classify_snapshot,
)


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def relationship_id(edge):
    identity = {
        "source": edge.get("source"),
        "target": edge.get("target"),
        "relation": edge.get("relation"),
    }

    return "rel:" + digest(identity)


def relationship_metadata(edge):
    return {
        "schema": SCHEMA_VERSION,
        "identity": {
            "relationship_id": relationship_id(edge),
            "source": edge.get("source"),
            "target": edge.get("target"),
            "relation": edge.get("relation"),
        },
        "evidence": {
            "observation_hash": None,
            "evidence_bundle_hash": None,
            "method": None,
            "transformation": None,
            "sample_size": None,
            "lag": None,
            "analysis_version": None,
        },
        "verification": {
            "signature_status": "not_verified",
            "trusted_key_id": None,
            "chain_status": "not_applicable",
            "statistical_reproduction": "not_verified",
        },
        "uncertainty": {
            "confidence_interval": None,
            "multiple_testing": "not_evaluated",
            "temporal_stability": "not_evaluated",
            "limitations": [
                "semantic_relationship",
                "weight_not_calibrated_probability",
            ],
        },
        "lifecycle": {
            "first_observed": None,
            "last_evaluated": None,
            "status": "semantic",
            "changes": [],
        },
        "publication": {
            "artifact_hash": digest(edge),
            "manifest_reference": None,
            "semantic_eligible": True,
            "verified_eligible": False,
        },
        "source_weight": edge.get("weight"),
    }


def historical_index(snapshots):
    result = []

    for index, snapshot in enumerate(snapshots):
        kind = classify_snapshot(snapshot)

        result.append({
            "index": index,
            "type": kind,
            "content_hash": digest(snapshot),
            "timestamp": snapshot.get("timestamp"),
            "node_count": snapshot.get("node_count"),
            "edge_count": snapshot.get("edge_count"),
            "cryptographic_chain_status": (
                "not_applicable"
                if kind == "historical_graph_snapshot"
                else "unverified"
            ),
        })

    return result


def build_metadata_index(graph, snapshots):
    edges = graph.get("edges", [])

    metadata = [
        relationship_metadata(edge)
        for edge in edges
    ]

    metadata.sort(
        key=lambda item:
            item["identity"]["relationship_id"]
    )

    result = {
        "schema": "volatiai-metadata-index-v1",
        "graph_hash": digest(graph),
        "relationships": metadata,
        "history": historical_index(snapshots),
    }

    result["index_hash"] = digest(result)

    return result
