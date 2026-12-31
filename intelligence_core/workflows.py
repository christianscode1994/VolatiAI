from dataclasses import dataclass

from .contracts import canonical_hash


@dataclass(frozen=True)
class WorkflowManifest:
    workflow: str
    source_commit: str
    input_hashes: tuple
    output_hash: str

    def validate(self):
        if not all([
            self.workflow,
            self.source_commit,
            self.input_hashes,
            self.output_hash,
        ]):
            raise ValueError(
                "Incomplete workflow manifest"
            )

        return True

    def identifier(self):
        self.validate()

        return canonical_hash({
            "workflow": self.workflow,
            "source_commit": self.source_commit,
            "input_hashes": list(
                self.input_hashes
            ),
            "output_hash": self.output_hash,
        })
