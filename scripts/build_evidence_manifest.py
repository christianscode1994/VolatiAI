#!/usr/bin/env python3
"""Run all required checks and build evidence_manifest.json."""
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO / "evidence_manifest.json"
EVIDENCE_DIR = Path(os.environ.get(
    "VOLATIAI_EVIDENCE_DIR",
    "/tmp/volatiai-evidence-" + datetime.now().strftime("%Y%m%d-%H%M%S"),
))
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED = [
    ("worker_authenticated_shards",   ["node", "--test", "tests/worker_authenticated_shards.test.mjs"]),
    ("worker_scheduled_collection",   ["node", "--test", "tests/worker_scheduled_collection.test.mjs"]),
    ("worker_response_compatibility", ["node", "--test", "tests/worker_response_compatibility.test.mjs"]),
    ("worker_network_isolation",      ["node", "--test", "tests/worker_network_isolation.test.mjs"]),
    ("v7_runtime_security",           ["python3", "scripts/volatiai_evidence_gate_v7.py"]),
    ("v8_transaction_faults",         ["python3", "-m", "unittest", "discover", "-s", "tests",
                                        "-p", "test_transaction_faults_v8.py", "-v"]),
    ("public_readonly_invariants",    ["node", "--test", "tests/hardening_policy.test.mjs"]),
]

def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def run_check(name, cmd):
    log = EVIDENCE_DIR / f"{name}.log"
    print(f"--- {name} ---")
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           cwd=REPO, timeout=300)
        log.write_text(
            f"$ {' '.join(cmd)}\n\nSTDOUT:\n{r.stdout}\n\nSTDERR:\n{r.stderr}\n\nEXIT: {r.returncode}\n"
        )
        return {"status": "pass" if r.returncode == 0 else "fail",
                "exit_code": r.returncode, "evidence": str(log)}
    except subprocess.TimeoutExpired:
        log.write_text("TIMEOUT after 300s\n")
        return {"status": "timeout", "exit_code": -1, "evidence": str(log)}

def file_hashes(root):
    out = {}
    for rel in ("workers/sector-slow/src/index.js",
                "workers/sector-dense/src/index.js"):
        f = Path(root) / rel
        if f.exists():
            out[rel] = sha256(f)
    return out

def _validate_candidate(candidate):
    """Fail fast on obviously bad candidate path. Return (ok, error)."""
    p = Path(candidate)
    if not p.exists():
        return False, f"candidate_root does not exist: {candidate}"
    if not p.is_dir():
        return False, f"candidate_root is not a directory: {candidate}"
    for rel in ("workers/sector-slow/src/index.js",
                "workers/sector-dense/src/index.js"):
        if not (p / rel).exists():
            return False, f"candidate missing required file: {rel}"
    return True, None


def main():
    env = os.environ.copy()
    candidate = env.get("VOLATIAI_CANDIDATE")
    baseline = env.get("VOLATIAI_BASELINE", str(REPO))
    if not candidate:
        print("VOLATIAI_CANDIDATE not set; using repo root", file=sys.stderr)
        candidate = str(REPO)
        env["VOLATIAI_CANDIDATE"] = candidate
    env["VOLATIAI_BASELINE"] = baseline

    ok, err = _validate_candidate(candidate)
    if not ok:
        print(f"INVALID CANDIDATE: {err}", file=sys.stderr)
        print(f"Manifest NOT written (kept previous state at {MANIFEST_PATH})",
              file=sys.stderr)
        return 2

    checks = {}
    for name, cmd in REQUIRED:
        # Re-inject env for each subprocess
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               cwd=REPO, timeout=300, env=env)
            log = EVIDENCE_DIR / f"{name}.log"
            log.write_text(
                f"$ {' '.join(cmd)}\n\nSTDOUT:\n{r.stdout}\n\nSTDERR:\n{r.stderr}\n\nEXIT: {r.returncode}\n"
            )
            checks[name] = {"status": "pass" if r.returncode == 0 else "fail",
                            "exit_code": r.returncode, "evidence": str(log)}
            print(f"  {name}: {checks[name]['status']}")
        except subprocess.TimeoutExpired:
            log = EVIDENCE_DIR / f"{name}.log"
            log.write_text("TIMEOUT after 300s\n")
            checks[name] = {"status": "timeout", "exit_code": -1, "evidence": str(log)}
            print(f"  {name}: timeout")

    manifest = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "candidate_root": candidate,
        "baseline_root": baseline,
        "candidate_hashes": file_hashes(candidate),
        "baseline_hashes": file_hashes(baseline),
        "required_checks": checks,
        "evidence_dir": str(EVIDENCE_DIR),
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"\nManifest written: {MANIFEST_PATH}")

    failing = [k for k, c in checks.items() if c["status"] != "pass"]
    if failing:
        print(f"FAIL: {failing}", file=sys.stderr)
        return 1
    print("PASS: all required checks passed")
    return 0

if __name__ == "__main__":
    sys.exit(main())
