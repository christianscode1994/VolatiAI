#!/usr/bin/env python3
"""Secret scanner for the VolatiAI repo. Repo-scoped; never dumps secrets."""
from __future__ import annotations
import re
import subprocess
import sys
from pathlib import Path

PATTERNS = [
    ("pem_private_key",  re.compile(r"BEGIN (RSA|EC|OPENSSH|PGP|DSA) PRIVATE KEY")),
    ("openai_key",       re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("github_pat",       re.compile(r"ghp_[A-Za-z0-9]{30,}")),
    ("github_oauth",     re.compile(r"gho_[A-Za-z0-9]{30,}")),
    ("slack_token",      re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
    ("aws_access_key",   re.compile(r"AKIA[0-9A-Z]{16}")),
    ("evm_private_key",  re.compile(r"0x[0-9a-fA-F]{64}")),
]

# Well-known public constants that match the EVM 64-hex pattern but are
# not secrets. Any ERC-20/721 codebase contains these.
KNOWN_CONSTANTS = {
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",  # Transfer event topic
    "0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925",  # Approval event topic
    "0x17307eab39ab6107e8899845ad3d59bd9653f200f220920489ca2b5937696c31",  # ApprovalForAll
    "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",  # EIP-1967 impl slot
    "0xb53127684a568b3173ae13b9f8a6016e019cec0a06c1f7dc93c68a4a6c9f38b9",  # EIP-1967 admin slot
    "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50",  # EIP-1967 beacon slot
}

# Contextual markers: if the 64-hex is preceded by any of these within 60
# chars, treat it as a public hash (transaction, block, etc.).
TX_CONTEXT_MARKERS = (
    "basescan.org/tx/", "etherscan.io/tx/", "arbiscan.io/tx/", "polygonscan.com/tx/",
    "tx/", "tx=", "transaction:", "txhash:", "tx_hash:", "tx hash:",
    "blockhash:", "block_hash:", "block hash:",
)

# Explicitly acknowledged paths. These are not failures.
# .x402scan-wallet: confirmed 2026-12-26 to contain a test SIWX-registration
# key with no funds and no privileges. Rotate if ever registered for a real
# purpose; do not fund the address.
ACKNOWLEDGED_PATHS = {
    ".x402scan-wallet",
}


def git_files(*args):
    try:
        out = subprocess.check_output(
            ["git", "ls-files", "-z", *args], stderr=subprocess.DEVNULL
        )
    except subprocess.CalledProcessError:
        return []
    return [f for f in out.decode("utf-8", errors="replace").split("\0") if f]


def is_known_constant(token: str) -> bool:
    return token.lower() in KNOWN_CONSTANTS


def is_contextual_tx_hash(line: str, match_start: int) -> bool:
    ctx = line[max(0, match_start - 60):match_start].lower()
    return any(marker in ctx for marker in TX_CONTEXT_MARKERS)


def scan_file(path: Path, label: str):
    if not path.is_file():
        return []
    if str(path) in ACKNOWLEDGED_PATHS:
        return []
    try:
        data = path.read_bytes()
    except OSError:
        return []
    if b"\x00" in data[:4096]:
        return []
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()

    hits = []
    for name, rx in PATTERNS:
        for m in rx.finditer(text):
            token = m.group(0)
            # Suppress known constants (only relevant to evm_private_key)
            if name == "evm_private_key" and is_known_constant(token):
                continue
            line_no = text.count("\n", 0, m.start()) + 1
            line = lines[line_no - 1] if 0 < line_no <= len(lines) else ""
            col_in_line = m.start() - (text.rfind("\n", 0, m.start()) + 1)
            if name == "evm_private_key" and is_contextual_tx_hash(line, col_in_line):
                continue
            hits.append((name, label, str(path), line_no))
    return hits


def main() -> int:
    if not Path(".git").is_dir():
        print("ERROR: must run from repository root (no .git here).", file=sys.stderr)
        return 2

    hits = []
    for f in git_files("--cached"):
        hits += scan_file(Path(f), "tracked")
    for f in git_files("--others", "--exclude-standard"):
        hits += scan_file(Path(f), "untracked")

    # Deduplicate while preserving order
    seen = set()
    unique_hits = []
    for h in hits:
        if h not in seen:
            seen.add(h)
            unique_hits.append(h)

    if not unique_hits:
        print("secret scan: clean")
        return 0

    print(f"SECRET SCAN FOUND {len(unique_hits)} HIT(S):", file=sys.stderr)
    for name, label, f, line in sorted(unique_hits):
        loc = f"{f}:{line}" if line else f
        print(f"  [{name}] ({label}) {loc}", file=sys.stderr)

    if any(label == "tracked" for _, label, _, _ in unique_hits):
        print("", file=sys.stderr)
        print("CRITICAL: secrets in TRACKED files are (or were) in the public repo.",
              file=sys.stderr)
        print("Rotate them immediately. History purge alone is not enough.",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
