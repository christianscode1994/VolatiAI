from .envelope import EvidenceEnvelope


def adapt_signal(record, source):
    required = [
        "id",
        "metric",
        "value",
        "unit",
        "observed_at",
        "valid_at",
        "evidence_hash",
    ]

    missing = [
        key for key in required
        if key not in record
    ]

    if missing:
        raise ValueError(
            f"Missing signal fields: {missing}"
        )

    return EvidenceEnvelope(
        version=1,
        identifier=str(record["id"]),
        kind="signal",
        source=source,
        observed_at=record["observed_at"],
        valid_at=record["valid_at"],
        payload={
            "metric": record["metric"],
            "value": record["value"],
            "unit": record["unit"],
        },
        provenance=(
            record["evidence_hash"],
        ),
    )
