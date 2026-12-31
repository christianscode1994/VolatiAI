from dataclasses import dataclass


@dataclass(frozen=True)
class InvariantResult:
    name: str
    passed: bool
    reason: str


def require(condition, name, reason):
    return InvariantResult(
        name=name,
        passed=bool(condition),
        reason="" if condition else reason,
    )


def validate_observations(observations):
    results = []

    identifiers = set()

    for observation in observations:
        try:
            observation.validate()

            results.append(
                require(
                    observation.identifier
                    not in identifiers,
                    "unique_observation_id",
                    "Duplicate observation identifier",
                )
            )

            identifiers.add(
                observation.identifier
            )

        except Exception as error:
            results.append(
                InvariantResult(
                    "observation_contract",
                    False,
                    str(error),
                )
            )

    if not observations:
        results.append(
            InvariantResult(
                "nonempty_evidence",
                False,
                "No observations supplied",
            )
        )

    return results


def acceptance(results):
    return bool(results) and all(
        result.passed for result in results
    )
