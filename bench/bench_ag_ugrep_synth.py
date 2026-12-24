#!/usr/bin/env python3
"""Pasada suplementaria: ag y ugrep sobre el corpus sintetico-51k.
Misma metodologia que bench_popular.py (mediana de 7, 1 warmup, modo -l).
Motivo: ag/ugrep desaparecieron de /usr/bin a mitad de la corrida
principal (reinicio del servicio/VM) y fueron reinstalados despues.

Uso: bench_ag_ugrep_synth.py [out.json] [--root DIR]
El directorio del corpus también puede venir de BENCH_SYNTH_DIR
(default: ~/bench-corpus-big, el mismo default que bench_popular.py)."""
import argparse, json, os, statistics, subprocess, time

_ap = argparse.ArgumentParser(description="Pasada suplementaria ag/ugrep sobre el corpus sintético")
_ap.add_argument("out", nargs="?", default="raw_ag_ugrep_synth.json")
_ap.add_argument("--root", default=os.environ.get("BENCH_SYNTH_DIR", os.path.expanduser("~/bench-corpus-big")))
_args = _ap.parse_args()

ROOT = _args.root
QUERIES = [
    ("Q1-aguja", "ZQX_NEEDLE_SYMBOL", False),
    ("Q2-regex-media", "fn [a-z_]+_handler", False),
    ("Q3-ubicuo", "compute_total", False),
    ("Q4-sin-literal", "[0-9]{4}", False),
    ("Q5-fixed-mitad", "// def fake(", True),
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
print("OK suplemento")
