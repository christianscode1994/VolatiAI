from pathlib import Path
from hashlib import sha256
from collections import Counter
import json


REQUIRED = {
    "sectors": "config/active_sectors.json",
    "licenses": "config/source_licenses.json",
    "metadata": "data/metadata.json",
    "graph": "data/graph/evidence_graph.json",
}


def load(root, relative):
    path = root / relative

    if not path.is_file():
        raise FileNotFoundError(relative)

    raw = path.read_bytes()

    return {
        "path": relative,
        "sha256": sha256(raw).hexdigest(),
        "value": json.loads(raw),
    }


def describe(value):
    if isinstance(value, dict):
        return {
            "type": "object",
            "fields": sorted(value),
        }

    if isinstance(value, list):
        sample = value[:3]

        return {
            "type": "array",
            "count": len(value),
            "sample_types": [
                type(item).__name__
                for item in sample
            ],
            "sample_fields": [
                sorted(item)
                for item in sample
                if isinstance(item, dict)
            ],
        }

    return {
        "type": type(value).__name__,
    }


def candidate_identifiers(value):
    candidates = Counter()

    if not isinstance(value, list):
        return {}

    for item in value:
        if isinstance(item, str):
            candidates["string_item"] += 1

        elif isinstance(item, dict):
            for key in (
                "id",
                "name",
                "sector",
                "sector_name",
                "source",
            ):
                if isinstance(
                    item.get(key), str
                ):
                    candidates[key] += 1

    return dict(candidates)


def analyze(root):
    root = Path(root).resolve()

    loaded = {
        name: load(root, relative)
        for name, relative
        in REQUIRED.items()
    }

    descriptions = {
        name: describe(item["value"])
        for name, item in loaded.items()
    }

    sectors = loaded["sectors"]["value"]
    licenses = loaded["licenses"]["value"]
    metadata = loaded["metadata"]["value"]
    graph = loaded["graph"]["value"]

    failures = []
    unresolved = []

    if not isinstance(sectors, list):
        failures.append(
            "active_sectors_not_array"
        )

    if not isinstance(licenses, dict):
        failures.append(
            "source_licenses_not_object"
        )

    if not isinstance(metadata, dict):
        failures.append(
            "metadata_not_object"
        )

    if not isinstance(graph, dict):
        failures.append(
            "graph_not_object"
        )

    identifiers = candidate_identifiers(
        sectors
    )

    if len(identifiers) != 1:
        unresolved.append(
            "sector_identifier_mapping_unverified"
        )

    if isinstance(metadata, dict):
        observations = metadata.get(
            "observations"
        )

        if not isinstance(
            observations, (list, dict)
        ):
            unresolved.append(
                "observation_structure_unverified"
            )

    if isinstance(graph, dict):
        edges = graph.get("edges")

        if not isinstance(edges, list):
            unresolved.append(
                "graph_edge_structure_unverified"
            )

    report = {
        "version": 1,
        "files": {
            name: {
                "path": item["path"],
                "sha256": item["sha256"],
            }
            for name, item in loaded.items()
        },
        "descriptions": descriptions,
        "identifier_candidates": identifiers,
        "failures": failures,
        "unresolved": unresolved,
        "approved": (
            not failures
            and not unresolved
        ),
    }

    return report


if __name__ == "__main__":
    root = Path.cwd()

    report = analyze(root)

    output = (
        root /
        ".volatiai-acceptance" /
        "real_data_conformance.json"
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output.write_text(
        json.dumps(
            report,
            indent=2,
            sort_keys=True,
        )
    )

    print(json.dumps({
        "approved": report["approved"],
        "identifier_candidates":
            report["identifier_candidates"],
        "failures": report["failures"],
        "unresolved": report["unresolved"],
        "report": str(output),
    }, indent=2))

    if not report["approved"]:
        raise SystemExit(1)
