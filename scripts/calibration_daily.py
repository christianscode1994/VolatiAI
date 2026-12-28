#!/usr/bin/env python3
"""Daily cron: capture -> score -> aggregate."""
import subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

def run(cmd):
    label = cmd[-1].split("/")[-1]
    print(f"=== {label} ===")
    return subprocess.run(cmd, cwd=REPO).returncode

def main():
    rc = 0
    rc |= run([sys.executable, "scripts/capture_signals.py"])
    rc |= run([sys.executable, "intelligence_v7/calibration/score_captured.py"])
    rc |= run([sys.executable, "intelligence_v7/calibration/aggregate.py"])
    return rc

if __name__ == "__main__":
    sys.exit(main())
