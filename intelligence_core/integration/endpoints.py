from pathlib import Path
import re


URL_PATTERN = re.compile(
    r'https?://[^\s"\'`<>]+'
)


def discover_endpoints(path):
    path = Path(path)

    text = path.read_text(
        encoding="utf-8"
    )

    results = []

    for number, line in enumerate(
        text.splitlines(), 1
    ):
        if "fetch(" not in line:
            continue

        urls = URL_PATTERN.findall(line)

        for url in urls:
            results.append({
                "file": str(path),
                "line": number,
                "url": url,
                "classification":
                    "direct_fetch_literal",
            })

        if not urls:
            results.append({
                "file": str(path),
                "line": number,
                "url": None,
                "classification":
                    "dynamic_fetch_unresolved",
            })

    return results
