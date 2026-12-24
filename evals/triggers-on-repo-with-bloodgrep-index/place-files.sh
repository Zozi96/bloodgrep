#!/usr/bin/env bash
# Builds the repo the prompt talks about, in the current folder.
set -eu
python3 - <<'PY'
import os, subprocess
def w(p, t):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as f:
        f.write(t)
subprocess.run(["git", "init", "-q", "service"], check=True)
os.makedirs("service/.bloodgrep", exist_ok=True)
w("service/.gitignore", ".bloodgrep/\n")
for i in range(8):
    w(f"service/src/util_{i:02d}.ts", f"export function util{i}() {{ return {i}; }}\n")
w("service/src/refund.ts", "export function handle_refund(id: string) { return id; }\n")
w("service/src/payout.ts", "export function handle_payout(id: string) { return id; }\n")
PY
