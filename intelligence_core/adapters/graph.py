from .envelope import EvidenceEnvelope


def adapt_edge(record, source):
    required = [
        "source_node",
        "target_node",
        "relation",
        "valid_at",
        "observed_at",
        "evidence_hash",
    ]

    for key in required:
        if key not in record:
            raise ValueError(
                f"Missing graph field: {key}"
            )

    if record["relation"] == "causal":
        if not record.get(
            "causal_evidence_verified", False
        ):
            raise ValueError(
                "Unverified causal relationship"
            )

    identifier = (
        f'{record["source_node"]}:'
        f'{record["relation"]}:'
        f'{record["target_node"]}'
    )

    return EvidenceEnvelope(
        version=1,
        identifier=identifier,
        kind="graph_edge",
        source=source,
        observed_at=record["observed_at"],
        valid_at=record["valid_at"],
        payload={
            "source_node":
                record["source_node"],
            "target_node":
                record["target_node"],
            "relation":
                record["relation"],
        },
        provenance=(
            record["evidence_hash"],
        ),
    )
