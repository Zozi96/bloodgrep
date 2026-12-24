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
w("service/.gitignore", ".spoor/\n")
for i in range(8):
    w(f"service/src/util_{i:02d}.ts", f"export function util{i}() {{ return {i}; }}\n")
w("service/src/refund.ts", "export function handle_refund(id: string) { return id; }\n")
w("service/src/payout.ts", "export function handle_payout(id: string) { return id; }\n")
PY
# Build a REAL index. An empty .spoor/ folder is not an index: the
# product only recognises the folder when it contains base.bgi
# (has_index_marker in src/index/format.blood), and an empty hidden
# folder is invisible to the agent's file tools — the previous fixture
# tested a trigger that could not fire. spoor on PATH is a
# documented suite prerequisite (evals/README.md); set -eu makes a
# missing binary fail the scaffold loudly. --no-daemon keeps the
# fixture from waking the user's global daemon for a throwaway repo.
spoor index service --no-daemon >/dev/null
