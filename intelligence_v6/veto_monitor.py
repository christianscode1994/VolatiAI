import json

from intelligence_v6.release_gate import (
    evaluate_release,
)


REMEDIATION = {
    "metadata_not_supplied":
        "Supply validated release metadata",
    "production_evidence_binding_unverified":
        "Bind signed snapshots to graph evidence",
    "trusted_signature_verification_unverified":
        "Verify signatures against trusted keys",
    "v4_statistical_reproduction_unverified":
        "Reproduce V4 calculations from observations",
}


def monitor():
    report = evaluate_release()

    issues = (
        report["blockers"]
        + report["incomplete"]
    )

    return {
        "status": report["status"],
        "publication_allowed":
            report["publication_allowed"],
        "issues": [
            {
                "code": issue,
                "suggestion": REMEDIATION.get(
                    issue,
                    "Inspect artifact or validation failure",
                ),
            }
            for issue in issues
        ],
        "manifest_hash":
            report["manifest_hash"],
    }


def main():
    print(json.dumps(
        monitor(),
        indent=2,
        sort_keys=True,
    ))


if __name__ == "__main__":
    main()
