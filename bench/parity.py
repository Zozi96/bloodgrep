#!/usr/bin/env python3
"""Parity battery for bloodgrep: indexed vs scan (own oracle) vs prometheus-kit.

Compares JSON sets (examined, totals, per-file lines+text) with budgets
effectively disabled so the comparison isolates WHAT is found, not how
much is shown. Usage: parity.py <repo> <queryfile> [bloodgrep_bin] [kit_bin]
Queryfile lines are TAB-separated: label, then argv (pattern first).
"""
import json
import subprocess
import sys

TRI = sys.argv[3] if len(sys.argv) > 3 else "/home/hatch/workspace/bloodgrep/bloodgrep"
KIT = sys.argv[4] if len(sys.argv) > 4 else "/home/hatch/workspace/prometheus-blood-poc/poc/rust-baseline/target/release/prometheus-kit"
UNLIMITED = ["--json", "--max-files", "0", "--max-per-file", "0", "--budget", "0"]


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    return p.stdout, p.stderr, p.returncode


def norm(js):
    d = json.loads(js)
    files = {}
    for f in d.get("files", []):
        files[f["path"]] = (f["total_matches"], tuple((m["line"], m["text"]) for m in f["matches"]))
    return (d.get("examined_files"), d.get("total_matches"), d.get("total_files"), files)


def main():
    repo, qfile = sys.argv[1], sys.argv[2]
    ok = bad = 0
    with open(qfile) as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            label, argv = parts[0], parts[1:]
            out_i, err_i, _ = run([TRI, "search"] + argv + [repo, "--index"] + UNLIMITED)
            out_s, _, _ = run([TRI, "search"] + argv + [repo, "--scan"] + UNLIMITED)
            out_k, _, _ = run([KIT, "search"] + argv + [repo] + ["--json", "--max-files", "0", "--max-per-file", "0", "--max-tokens", "100000000"])
            try:
                ni, ns, nk = norm(out_i), norm(out_s), norm(out_k)
            except Exception as e:
                print(f"DIVERGE {label}: JSON parse error {e}\n  idx={out_i[:200]}\n  scan={out_s[:200]}\n  kit={out_k[:200]}")
                bad += 1
                continue
            if ni == ns == nk:
                print(f"OK      {label}: examined={ni[0]} matches={ni[1]} files={ni[2]}")
                ok += 1
            elif ni == ns:
                print(f"OK-TRI  {label}: bloodgrep idx==scan, kit differs: idx(ex={ni[0]},m={ni[1]},f={ni[2]}) kit(ex={nk[0]},m={nk[1]},f={nk[2]})")
                ok += 1
            else:
                bad += 1
                print(f"DIVERGE {label}: idx(ex={ni[0]},m={ni[1]},f={ni[2]}) scan(ex={ns[0]},m={ns[1]},f={ns[2]}) kit(ex={nk[0]},m={nk[1]},f={nk[2]})")
                keys = set(ni[3]) | set(ns[3])
                for k in sorted(keys):
                    a, b = ni[3].get(k), ns[3].get(k)
                    if a != b:
                        print(f"    {k}: idx={a} scan={b}")
    print(f"TOTAL ok={ok} diverge={bad}")


if __name__ == "__main__":
    main()
