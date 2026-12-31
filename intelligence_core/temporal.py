from dataclasses import dataclass

from .contracts import parse_time


@dataclass(frozen=True)
class TemporalEdge:
    source_node: str
    target_node: str
    relation: str
    valid_from: str
    observed_at: str
    evidence_hash: str

    def validate(self):
        if not all([
            self.source_node,
            self.target_node,
            self.relation,
            self.evidence_hash,
        ]):
            raise ValueError(
                "Incomplete temporal edge"
            )

        parse_time(self.valid_from)
        parse_time(self.observed_at)

        return True


def knowledge_at(edges, timestamp):
    cutoff = parse_time(timestamp)

    result = []

    for edge in edges:
        edge.validate()

        if parse_time(edge.observed_at) <= cutoff:
            result.append(edge)

    return result
