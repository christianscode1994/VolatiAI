#!/usr/bin/env python3
"""Run compute_graph.py --v3 (dry-run) and fail loudly if the graph degraded.

Exit 0: graph healthy.
Exit 1: candidate empty, or shrank >10% vs previous, or unparseable output.
"""
import re, subprocess, sys

def run(args):
    print("$", " ".join(args), flush=True)
    r = subprocess.run(args, capture_output=True, text=True)
    if r.stdout: print(r.stdout, end="")
    if r.stderr: print(r.stderr, end="", file=sys.stderr)
    return r.returncode, r.stdout + r.stderr

rc, out = run(["python3", "scripts/compute_graph.py", "--v3"])
if rc != 0:
    print(f"FAIL: compute_graph exited {rc}")
    sys.exit(1)

m_prev = re.search(r"Previous: (\d+) nodes, (\d+) edges", out)
m_cand = re.search(r"Candidate: (\d+) nodes, (\d+) edges", out)
if not m_prev or not m_cand:
    print("FAIL: could not parse Previous/Candidate node counts")
    sys.exit(1)

pn, pe = int(m_prev.group(1)), int(m_prev.group(2))
cn, ce = int(m_cand.group(1)), int(m_cand.group(2))

if cn == 0:
    print(f"FAIL: candidate is empty (previous {pn} nodes, {pe} edges)")
    sys.exit(1)
if pn > 0 and cn < 0.9 * pn:
    print(f"FAIL: candidate shrank >10%: {pn} -> {cn} nodes")
    sys.exit(1)

print(f"PASS: {pn}/{pe} -> {cn}/{ce}")
