#!/usr/bin/env python3
"""Supplementary run: ag and ugrep over the synthetic-51k corpus.
Same methodology as bench_popular.py (median of 7, 1 warmup, -l mode).
Reason: ag/ugrep disappeared from /usr/bin midway through the main run
(service/VM restart) and were reinstalled afterward.

Usage: bench_ag_ugrep_synth.py [out.json] [--root DIR]
The corpus directory can also come from BENCH_SYNTH_DIR
(default: ~/bench-corpus-big, the same default as bench_popular.py)."""
import argparse, json, os, statistics, subprocess, time

_ap = argparse.ArgumentParser(description="Supplementary ag/ugrep run on the synthetic corpus")
_ap.add_argument("out", nargs="?", default="raw_ag_ugrep_synth.json")
_ap.add_argument("--root", default=os.environ.get("BENCH_SYNTH_DIR", os.path.expanduser("~/bench-corpus-big")))
_args = _ap.parse_args()

ROOT = _args.root
QUERIES = [
    ("Q1-needle", "ZQX_NEEDLE_SYMBOL", False),
    ("Q2-regex-mid", "fn [a-z_]+_handler", False),
    ("Q3-ubiquitous", "compute_total", False),
    ("Q4-no-literal", "[0-9]{4}", False),
    ("Q5-fixed-half", "// def fake(", True),
]
EXCL = ["--exclude-dir=.git", "--exclude-dir=.bloodgrep", "--exclude-dir=.tgrep", "--exclude-dir=gen_ignored"]

def run(cmd):
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return (time.perf_counter() - t0) * 1000, p

def median_ms(cmd, n=7):
    run(cmd)
    return statistics.median([run(cmd)[0] for _ in range(n)])

def relset(stdout, root):
    out = set()
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        if os.path.isabs(line):
            line = os.path.relpath(line, root)
        out.add(line[2:] if line.startswith("./") else line)
    return out

res = {}
for qlabel, pat, fixed in QUERIES:
    cmds = {
        "ag": ["ag", "-l"] + (["-F"] if fixed else []) + ["--", pat, ROOT],
        "ugrep": ["ugrep", "-r", "-l"] + (["-F"] if fixed else []) + EXCL + [pat, ROOT],
    }
    res[qlabel] = {}
    for tool, cmd in cmds.items():
        ms = median_ms(cmd)
        _, p = run(cmd)
        res[qlabel][tool] = {"ms": ms, "files": sorted(relset(p.stdout, ROOT))}
        print(f"{qlabel} {tool}: {ms:.1f} ms files={len(res[qlabel][tool]['files'])}", flush=True)

with open(_args.out, "w") as fh:
    json.dump(res, fh, indent=1)
print("OK supplementary")
