from intelligence_core.contracts import (
    parse_time,
)


def replay_at(envelopes, timestamp):
    cutoff = parse_time(timestamp)

    result = []

    for envelope in envelopes:
        envelope.validate()

        if (
            parse_time(envelope.observed_at)
            <= cutoff
        ):
            result.append(envelope)

    return sorted(
        result,
        key=lambda item: item.identifier,
    )
