#!/usr/bin/env python3

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]

WORKERS = [
    ROOT / "workers/sector-slow/src/index.js",
    ROOT / "workers/sector-dense/src/index.js",
]

PATTERNS = {
    "query_controlled_readonly": re.compile(
        r"searchParams\.get\(['\"]readonly['\"]\)"
    ),
    "public_scheduled_invocation": re.compile(
        r"this\.scheduled\s*\("
    ),
}

def extract_fetch(source):
    marker = re.search(
        r"async\s+fetch\s*\([^)]*\)\s*\{",
        source,
    )

    if not marker:
        return None

    start = marker.end()
    depth = 1
    i = start

    while i < len(source) and depth:
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
        i += 1

    if depth:
        return None

    return start, source[start:i - 1]


def main():
    failures = []

    for path in WORKERS:
        print(f"\nChecking {path.relative_to(ROOT)}")

        if not path.exists():
            failures.append((str(path), 0, "worker_missing"))
            continue

        source = path.read_text()

        fetch = extract_fetch(source)

        if fetch is None:
            failures.append((str(path), 0, "fetch_not_found"))
            continue

        offset, body = fetch

        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(body):
                line = source.count("\n", 0, offset + match.start()) + 1
                failures.append((str(path), line, name))

        kv_write = re.compile(
            r"\b(?:env\.)?[A-Za-z_][\w.]*\.put\s*\("
            r"|\b(?:env\.)?[A-Za-z_][\w.]*\.delete\s*\("
        )

        for match in kv_write.finditer(body):
            line = source.count("\n", 0, offset + match.start()) + 1

            failures.append(
                (str(path), line, "kv_write_in_fetch")
            )

    print("\n=== RESULTS ===")

    if failures:
        for path, line, issue in failures:
            print(f"FAIL {path}:{line} {issue}")

        print(f"\nTotal findings: {len(failures)}")
        return 1

    print("PASS: No forbidden patterns detected")
    return 0


if __name__ == "__main__":
    sys.exit(main())
