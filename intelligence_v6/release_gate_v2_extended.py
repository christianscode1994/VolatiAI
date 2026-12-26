"""Extended release gate: runs release_gate_v2 and adds source_metadata integrity.

The original release_gate_v2 module is invoked unchanged as a subprocess.
This wrapper adds a `source_metadata_integrity` section to the output JSON
and, with --require-source-metadata, forces semantic publication_allowed to
False when source metadata integrity fails.
"""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
from pathlib import Path


def _run_gate_v2() -> dict:
    result = subprocess.run(
        [sys.executable, "-m", "intelligence_v6.release_gate_v2"],
        capture_output=True, text=True, check=False,
    )
    stdout = (result.stdout or "").strip()
    if not stdout:
        return {
            "_error": f"release_gate_v2 exited {result.returncode} with no stdout",
            "stderr_tail": (result.stderr or "")[-500:],
        }
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as e:
        return {
            "_error": f"release_gate_v2 produced invalid JSON: {e}",
            "stdout_tail": stdout[-500:],
            "stderr_tail": (result.stderr or "")[-500:],
        }


def _check_source_metadata(metadata_path, report_path) -> dict:
    try:
        from .source_metadata import verify_metadata_integrity
        ok, errs = verify_metadata_integrity(metadata_path, report_path)
        return {
            "ok": ok, "errors": errs,
            "files": {"metadata": str(metadata_path), "report": str(report_path)},
        }
    except Exception as e:
        return {
            "ok": False, "errors": [f"exception:{e!r}"],
            "files": {"metadata": str(metadata_path), "report": str(report_path)},
        }


def main(argv=None):
    p = argparse.ArgumentParser(prog="volatiai-release-gate-v2-extended")
    p.add_argument("--require-source-metadata", action="store_true",
                   help="Fail semantic gate when source metadata integrity fails")
    p.add_argument("--metadata", default="data/metadata.json")
    p.add_argument("--report", default="data/source_health_report.json")
    p.add_argument("--out", default=None)
    args = p.parse_args(argv)

    gate_result = _run_gate_v2()
    source_meta = _check_source_metadata(args.metadata, args.report)
    gate_result["source_metadata_integrity"] = source_meta

    if args.require_source_metadata and not source_meta["ok"]:
        if "semantic" in gate_result:
            gate_result["semantic"]["publication_allowed"] = False
            gate_result["semantic"]["status"] = "FAIL"
            gate_result["semantic"].setdefault("errors", []).extend(source_meta["errors"])

    output = json.dumps(gate_result, indent=2, sort_keys=True)
    print(output)
    if args.out:
        Path(args.out).write_text(output, encoding="utf-8")

    allowed = gate_result.get("semantic", {}).get("publication_allowed", False)
    return 0 if allowed else 1


if __name__ == "__main__":
    sys.exit(main())
