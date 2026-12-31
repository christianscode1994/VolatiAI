#!/usr/bin/env python3
"""Validate baseline + candidate resource measurements and emit an integrated record.

Reads:
  .volatiai-acceptance/resource_baseline.json    (must have approved=true)
  .volatiai-acceptance/resource_measurements.json (candidate)
Writes:
  .volatiai-acceptance/resource_measurements_integrated.json
Exits 0 if all four baseline gates pass, 1 otherwise.
"""
import json, pathlib, sys

base_dir = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".volatiai-acceptance")
base = base_dir / "resource_baseline.json"
cand = base_dir / "resource_measurements.json"
out = base_dir / "resource_measurements_integrated.json"

rec = {
    "baseline_approved": False,
    "baseline_source_present": False,
    "baseline_measurements_present": False,
    "candidate_resource_measurements_integrated": False,
    "measurements": None,
    "failures": [],
}

if base.exists():
    d = json.loads(base.read_text())
    rec["baseline_source_present"] = True
    rec["baseline_approved"] = bool(d.get("approved"))
    rec["baseline_measurements_present"] = bool(d.get("measurements"))
else:
    rec["failures"].append("baseline_source_missing")

if not rec["baseline_approved"] and "baseline_not_approved" not in rec["failures"]:
    rec["failures"].append("baseline_not_approved")
if rec["baseline_source_present"] and not rec["baseline_measurements_present"]:
    rec["failures"].append("baseline_measurements_missing")

if cand.exists():
    d = json.loads(cand.read_text())
    if d.get("measurements"):
        rec["candidate_resource_measurements_integrated"] = True
        rec["measurements"] = d["measurements"]
if not rec["candidate_resource_measurements_integrated"]:
    rec["failures"].append("candidate_resource_measurements_not_integrated")

out.write_text(json.dumps(rec, indent=2, sort_keys=True))
print("integrated:", out)
print("approved:", not rec["failures"])
print("failures:", rec["failures"])
sys.exit(0 if not rec["failures"] else 1)
