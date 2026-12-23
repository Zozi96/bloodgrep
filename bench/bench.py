#!/usr/bin/env python3
"""Latency bench for bloodgrep (median of N runs, wall clock).

Usage: bench.py <bloodgrep_bin> <corpus_big_dir> [kit_bin]
Measures: cold index build, incremental index (no changes / 10 files
touched), and search latency (indexed vs scan vs kit) on the big corpus.
The corpus is a generated fixture; this script writes .bloodgrep/ into
it and touches files, so never point it at a real repo.
"""
import os
import statistics
import subprocess
import sys
import time

TRI = sys.argv[1]
BIG = sys.argv[2]
KIT = sys.argv[3] if len(sys.argv) > 3 else None
N = 7


def timed(cmd):
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    return (time.perf_counter() - t0) * 1000, p


def median_ms(cmd, n=N):
    vals = [timed(cmd)[0] for _ in range(n)]
    return statistics.median(vals)


def main():
    # cold build
    subprocess.run([TRI, "drop", BIG], capture_output=True)
    ms, p = timed([TRI, "index", BIG])
    print(f"index build (cold)            {ms:9.1f} ms   {p.stdout.strip().splitlines()[0] if p.stdout else ''}")
    db = os.path.join(BIG, ".bloodgrep", "index.db")
    print(f"index size                    {os.path.getsize(db):>9} bytes")

    # incremental: no changes
    ms = median_ms([TRI, "index", BIG], 3)
    print(f"index incremental (no change) {ms:9.1f} ms (median of 3)")

    # incremental: 10 files touched (content change keeps size class)
    touched = []
    for i in range(10):
        path = os.path.join(BIG, f"pkg{i:02d}", f"file_{i:04d}.rs") if os.path.exists(os.path.join(BIG, f"pkg{i:02d}", f"file_{i:04d}.rs")) else None
        if path is None:
            # corpus-big layout: src/<dir>/fNNNN.rs -- discover instead
            break
        touched.append(path)
    if not touched:
        import glob
        touched = sorted(glob.glob(os.path.join(BIG, "src", "*", "*.rs")))[:10]
    for path in touched:
        with open(path, "a") as fh:
            fh.write("// bench touch\n")
    ms, _ = timed([TRI, "index", BIG])
    print(f"index incremental (10 touched){ms:9.1f} ms   files={len(touched)}")
    for path in touched:  # restore: remove the appended line
        with open(path) as fh:
            data = fh.read()
        with open(path, "w") as fh:
            fh.write(data.replace("// bench touch\n", ""))

    queries = [
        ("needle", ["ZQX_NEEDLE_SYMBOL"]),
        ("handler", ["fn [a-z_]+_handler"]),
        ("defpat", ["def [a-z_]+\\("]),
        ("compute", ["compute_total"]),
        ("degraded", ["[0-9]{4}"]),
    ]
    print(f"\n{'query':10} {'idx':>9} {'scan':>9} {'kit':>9}   (median of {N}, ms, JSON unlimited)")
    for label, argv in queries:
        idx = median_ms([TRI, "search"] + argv + [BIG, "--index", "--json", "--budget", "0", "--max-files", "0", "--max-per-file", "0"])
        scn = median_ms([TRI, "search"] + argv + [BIG, "--scan", "--json", "--budget", "0", "--max-files", "0", "--max-per-file", "0"])
        kit = median_ms([KIT, "search"] + argv + [BIG, "--json", "--max-files", "0", "--max-per-file", "0", "--max-tokens", "100000000"]) if KIT else float("nan")
        print(f"{label:10} {idx:9.1f} {scn:9.1f} {kit:9.1f}")


if __name__ == "__main__":
    main()
