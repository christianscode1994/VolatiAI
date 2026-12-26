import json
from pathlib import Path


def validate_registry():
    path = Path("server.json")

    if not path.exists():
        return {
            "valid": False,
            "reason": "server.json missing"
        }

    try:
        data = json.loads(path.read_text())
    except (ValueError, OSError) as exc:
        return {
            "valid": False,
            "reason": str(exc)
        }

    return {
        "json_valid": True,
        "name_present": bool(data.get("name")),
        "version_present": bool(data.get("version")),
        "description_present": bool(data.get("description")),
        "remotes_present": bool(data.get("remotes")),
        "official_schema_validated": False,
        "published_to_registry": "not_verified"
    }


if __name__ == "__main__":
    print(json.dumps(validate_registry(), indent=2))
