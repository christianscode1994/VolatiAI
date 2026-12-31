from dataclasses import dataclass


@dataclass(frozen=True)
class HookPolicy:
    name: str
    capabilities: frozenset


ALLOWED_CAPABILITIES = frozenset({
    "read_evidence",
    "validate",
    "normalize",
    "emit_report",
})


def validate_hook(policy):
    if not policy.name:
        raise ValueError(
            "Hook name missing"
        )

    forbidden = (
        policy.capabilities -
        ALLOWED_CAPABILITIES
    )

    if forbidden:
        raise PermissionError(
            f"Forbidden capabilities: {forbidden}"
        )

    return True


def execute_hook(policy, function, evidence):
    validate_hook(policy)

    if "read_evidence" not in policy.capabilities:
        raise PermissionError(
            "Evidence access denied"
        )

    return function(evidence)
