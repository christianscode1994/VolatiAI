#!/usr/bin/env python3
from pathlib import Path
import re
import sys

source = Path(
    "workers/sector-sparse/src/index.js"
).read_text()

start = source.find('if (action === "signal")')
end = source.find(
    'return json({ error: "not found" }, 404);',
    start
)

if start < 0 or end < 0:
    sys.exit("FAIL: Sparse signal handler not found")

handler = source[start:end]

if re.search(r"SECTOR_KV\s*\.\s*(put|delete)\s*\(", handler):
    sys.exit(
        "FAIL: GET signal handler mutates persistent KV state"
    )

print("PASS: Sparse signal handler contains no direct KV mutations")
