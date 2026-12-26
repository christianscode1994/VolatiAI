import copy

from .replay import replay


TOOLS = [
    {
        "name": "volatiai_graph",
        "description": "Read verified evidence graph",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "volatiai_verify",
        "description": "Verify deterministic snapshot replay",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
]


class ReadOnlyMCP:
    def __init__(self, snapshot):
        self._snapshot = copy.deepcopy(snapshot)

    def handle(self, request):
        method = request.get("method")
        request_id = request.get("id")

        if method == "initialize":
            result = {
                "protocolVersion": "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "volatiai-v5-readonly",
                    "version": "0.1.0",
                },
            }

        elif method == "notifications/initialized":
            return None

        elif method == "ping":
            result = {}

        elif method == "tools/list":
            result = {"tools": TOOLS}

        elif method == "tools/call":
            params = request.get("params") or {}
            name = params.get("name")

            if name == "volatiai_graph":
                data = replay(self._snapshot)["graph"]

            elif name == "volatiai_verify":
                from .replay import verify_replay
                data = verify_replay(self._snapshot)

            else:
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32602,
                        "message": "Unknown tool",
                    },
                }

            import json

            result = {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            data,
                            sort_keys=True,
                            allow_nan=False,
                        ),
                    }
                ],
                "isError": False,
            }

        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {
                    "code": -32601,
                    "message": "Method not found",
                },
            }

        if request_id is None:
            return None

        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": result,
        }
