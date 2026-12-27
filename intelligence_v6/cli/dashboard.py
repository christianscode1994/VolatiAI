"""Operational source-health dashboard CLI."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from ..source_health.report import render_dashboard_summary

def main(argv=None):
    p = argparse.ArgumentParser(prog="volatiai-source-health-dashboard")
    p.add_argument("--report", type=Path, default=None)
    p.add_argument("--legacy", action="store_true")
    p.add_argument("--destination", default="data/v6-publications")
    p.add_argument("--json", action="store_true")
    p.add_argument("--max-items", type=int, default=20)
    args = p.parse_args(argv)
    if args.legacy and args.report is not None and not args.report.exists():
        print(f"report not found: {args.report}", file=sys.stderr); return 2
    if args.legacy:
        report_path = args.report or Path("data/source_health_report.json")
        report = json.loads(report_path.read_text(encoding="utf-8"))
    else:
        if args.report is not None:
            raise SystemExit(
                "--report requires --legacy; "
                "verified active release is the default"
            )
        from intelligence_v6.consumers.gateway import load
        report = load(
            "health",
            destination=args.destination,
        )
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(render_dashboard_summary(report, max_items=args.max_items))
    return 0

if __name__ == "__main__":
    sys.exit(main())
