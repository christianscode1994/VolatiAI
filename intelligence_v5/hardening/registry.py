import json
import urllib.parse
import urllib.request
from pathlib import Path


REGISTRY = (
    "https://registry.modelcontextprotocol.io"
    "/v0/servers"
)


def inspect_local():
    data = json.loads(
        Path("server.json").read_text()
    )

    return {
        "name": data.get("name"),
        "version": data.get("version"),
        "remotes": data.get("remotes", []),
        "schema": data.get("$schema"),
        "schema_validated": False,
    }


def lookup_public():
    local = inspect_local()
    name = local["name"]

    query = urllib.parse.urlencode({
        "search": name,
        "version": "latest",
    })

    url = f"{REGISTRY}?{query}"

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "VolatiAI-verification-audit"
        },
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=12,
        ) as response:
            payload = json.load(response)

    except Exception as exc:
        return {
            "verified": False,
            "reason": str(exc),
        }

    entries = payload.get("servers", [])

    matches = []

    for entry in entries:
        server = entry.get("server", entry)

        if server.get("name") == name:
            matches.append(server)

    return {
        "verified": bool(matches),
        "matches": matches,
        "registry_response_received": True,
    }
