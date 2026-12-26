"""Operational source-health dashboard CLI."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from ..source_health.report import render_dashboard_summary

def main(argv=None):
    p = argparse.ArgumentParser(prog="volatiai-source-health-dashboard")
    p.add_argument("--report", type=Path, default=Path("data/source_health_report.json"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--max-items", type=int, default=20)
    args = p.parse_args(argv)
    if not args.report.exists():
        print(f"report not found: {args.report}", file=sys.stderr); return 2
    report = json.loads(args.report.read_text(encoding="utf-8"))
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(render_dashboard_summary(report, max_items=args.max_items))
    return 0

if __name__ == "__main__":
    sys.exit(main())
