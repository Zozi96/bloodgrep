#!/usr/bin/env bash
# Builds the repo the prompt talks about, in the current folder.
set -eu
python3 - <<'PY'
import os, subprocess
def w(p, t):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as f:
        f.write(t)
subprocess.run(["git", "init", "-q", "shop"], check=True)
for i in range(400):
    lines = [f"def step_{i}_{k}(cart):\n    return cart.items[{k}]\n" for k in range(6)]
    if i % 7 == 0 or i in (5, 11, 200, 201, 202, 333):
        lines += [f"def total_{i}_{k}(cart):\n    return legacy_total(cart, {k})\n" for k in range(i % 9 + 1)]
    w(f"shop/svc{i % 20:02d}/mod_{i:03d}.py", "\n".join(lines))
PY
