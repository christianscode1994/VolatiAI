from .envelope import EvidenceEnvelope


def adapt_source(record):
    required = [
        "id",
        "license",
        "observed_at",
        "valid_at",
        "evidence_hash",
    ]

    for key in required:
        if key not in record:
            raise ValueError(
                f"Missing source field: {key}"
            )

    allowed = {
        "CC0",
        "CC-BY",
        "PUBLIC_DOMAIN",
    }

    if record["license"] not in allowed:
        raise ValueError(
            "Unapproved source license"
        )

    return EvidenceEnvelope(
        version=1,
        identifier=record["id"],
        kind="source_metadata",
        source=record["id"],
        observed_at=record["observed_at"],
        valid_at=record["valid_at"],
        payload={
            "license": record["license"],
        },
        provenance=(
            record["evidence_hash"],
        ),
    )
