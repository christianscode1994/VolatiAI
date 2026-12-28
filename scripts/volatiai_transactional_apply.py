#!/usr/bin/env python3
"""
VolatiAI transactional apply CLI (fail-closed).

Modes:
  --check   (default) Run validation gate, no mutations.
  --apply   Apply candidate through transaction engine (requires manifest).
  --report  Print last transaction report.
  --help    Show usage, no mutations.

Any unknown flag or absence of --apply guarantees no file mutations.
"""
import argparse
import hashlib
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parent
MANIFEST_PATH = REPO / "evidence_manifest.json"

REQUIRED_CHECKS = [
    "worker_authenticated_shards",
    "worker_scheduled_collection",
    "worker_response_compatibility",
    "worker_network_isolation",
    "v7_runtime_security",
    "v8_transaction_faults",
    "public_readonly_invariants",
]


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog="volatiai_transactional_apply.py",
        description="VolatiAI transaction engine CLI (fail-closed). "
                    "No mutations unless --apply.",
    )
    g = p.add_mutually_exclusive_group()
    g.add_argument("--check",  action="store_true",
                   help="Run validation gates, no mutations (default)")
    g.add_argument("--apply",  action="store_true",
                   help="Apply candidate via transaction engine (requires manifest)")
    g.add_argument("--report", action="store_true",
                   help="Print last transaction report")
    return p.parse_args(argv)


def _sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify_manifest(candidate_root):
    if not MANIFEST_PATH.exists():
        return False, "manifest missing — run scripts/build_evidence_manifest.py"
    try:
        m = json.loads(MANIFEST_PATH.read_text())
    except Exception as e:
        return False, f"manifest unreadable: {e}"
    checks = m.get("required_checks", {})
    missing = [k for k in REQUIRED_CHECKS
               if checks.get(k, {}).get("status") != "pass"]
    if missing:
        return False, f"required checks not pass: {missing}"
    for rel, expected in m.get("candidate_hashes", {}).items():
        f = Path(candidate_root) / rel
        if not f.exists():
            return False, f"candidate file missing: {rel}"
        actual = _sha256(f)
        if actual != expected:
            return False, f"candidate hash mismatch for {rel}"
    return True, "ok"


def run_check():
    gate = SCRIPTS / "volatiai_validation_gate_v5.sh"
    if not gate.exists():
        print("ERROR: validation gate missing", file=sys.stderr)
        return 1
    return subprocess.run(["bash", str(gate)], env=os.environ.copy()).returncode


def call_engine(candidate_root, baseline_root):
    """Invoke volatiai_transaction_engine.apply_transaction.

    Actual signature:
      apply_transaction(root, candidate, precheck, postcheck, report_path, fault=None)
    """
    import tempfile
    sys.path.insert(0, str(SCRIPTS))
    try:
        from volatiai_transaction_engine import apply_transaction
    except ImportError as e:
        print(f"ERROR: cannot import engine: {e}", file=sys.stderr)
        return 1

    report_dir = Path(tempfile.mkdtemp(prefix="volatiai-transaction-report-"))
    report_path = report_dir / "report.json"

    def precheck(root, candidate, *args, **kwargs):
        # Before replacement: candidate files must pass node --check.
        for rel in ("workers/sector-slow/src/index.js",
                    "workers/sector-dense/src/index.js"):
            cand = Path(candidate) / rel
            if not cand.exists():
                raise RuntimeError(f"precheck missing candidate file: {cand}")
            r = subprocess.run(["node", "--check", str(cand)],
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(
                    f"precheck node --check failed for {rel}: {r.stderr}"
                )
        print(f"precheck ok: root={root} candidate={candidate}")

    def postcheck(root, candidate, *args, **kwargs):
        # After replacement: applied files must byte-match candidate.
        for rel in ("workers/sector-slow/src/index.js",
                    "workers/sector-dense/src/index.js"):
            applied = Path(root) / rel
            source  = Path(candidate) / rel
            if not applied.exists():
                raise RuntimeError(f"postcheck missing applied file: {applied}")
            if applied.read_bytes() != source.read_bytes():
                raise RuntimeError(f"postcheck mismatch: {rel}")
        print(f"postcheck ok: root={root} matches candidate={candidate}")

    try:
        apply_transaction(
            root=Path(baseline_root),
            candidate=Path(candidate_root),
            precheck=precheck,
            postcheck=postcheck,
            report_path=report_path,
        )
    except Exception as e:
        print(f"ERROR: apply_transaction failed: {e}", file=sys.stderr)
        return 1

    print(f"Transaction report: {report_path}")
    return 0


def run_apply():
    candidate = os.environ.get("VOLATIAI_CANDIDATE")
    baseline = os.environ.get("VOLATIAI_BASELINE", str(REPO))
    if not candidate:
        print("REFUSED: VOLATIAI_CANDIDATE not set", file=sys.stderr)
        return 2
    ok, msg = verify_manifest(candidate)
    if not ok:
        print(f"REFUSED: {msg}", file=sys.stderr)
        return 2
    print(f"Manifest verified. Applying candidate -> {baseline}")
    return call_engine(candidate, baseline)


def run_report():
    reports = sorted(
        Path("/tmp").glob("volatiai-transaction-report-*/report.json"),
        key=lambda p: p.stat().st_mtime, reverse=True,
    )
    if not reports:
        print("No transaction report found", file=sys.stderr)
        return 1
    print(reports[0].read_text())
    return 0


def main(argv=None):
    args = parse_args(argv)
    if args.report:
        return run_report()
    if args.apply:
        return run_apply()
    # --check and no-flag both run read-only checks
    return run_check()


if __name__ == "__main__":
    sys.exit(main())
