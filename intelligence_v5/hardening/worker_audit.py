from pathlib import Path
import re


WORKER = Path("workers/sector-slow/src/index.js")


def inspect_worker():
    text = WORKER.read_text()

    mutations = []

    for match in re.finditer(
        r"\b(?:env\.)?SECTOR_KV\.(put|delete)\s*\(",
        text,
    ):
        line = text.count("\n", 0, match.start()) + 1

        mutations.append({
            "line": line,
            "operation": match.group(1),
        })

    return {
        "worker": str(WORKER),
        "mutation_sites": mutations,
        "mutation_count": len(mutations),
        "read_only_routes_verified": False,
        "note": (
            "Static inspection cannot prove "
            "route-level write isolation."
        ),
    }
