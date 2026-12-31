from intelligence_core.workflows import (
    WorkflowManifest,
)


def adapt_workflow(record):
    required = [
        "workflow",
        "source_commit",
        "input_hashes",
        "output_hash",
    ]

    for key in required:
        if key not in record:
            raise ValueError(
                f"Missing workflow field: {key}"
            )

    manifest = WorkflowManifest(
        workflow=record["workflow"],
        source_commit=record["source_commit"],
        input_hashes=tuple(
            record["input_hashes"]
        ),
        output_hash=record["output_hash"],
    )

    return {
        "manifest_id": manifest.identifier(),
        "workflow": manifest.workflow,
        "source_commit":
            manifest.source_commit,
    }
