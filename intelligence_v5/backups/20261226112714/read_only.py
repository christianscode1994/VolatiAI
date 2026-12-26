import copy


class ReadOnlyIntelligence:
    """
    In-memory read-only adapter.

    No KV writes or network calls.
    """

    def __init__(self, snapshot):
        self._snapshot = copy.deepcopy(snapshot)

    def query_node(self, node_id):
        nodes = self._snapshot.get("nodes", [])

        for node in nodes:
            if node.get("id") == node_id:
                return copy.deepcopy(node)

        return None

    def query_edges(self, node_id):
        edges = self._snapshot.get("edges", [])

        return copy.deepcopy([
            edge for edge in edges
            if edge.get("source") == node_id
            or edge.get("target") == node_id
        ])
