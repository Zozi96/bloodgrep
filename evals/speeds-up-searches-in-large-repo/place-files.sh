#!/usr/bin/env bash
# Builds the repo the prompt talks about, in the current folder.
set -eu
python3 - <<'PY'
import os, subprocess
def w(p, t):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as f:
        f.write(t)
subprocess.run(["git", "init", "-q", "mono"], check=True)
w("mono/.gitignore", "node_modules/\n")
for i in range(2600):
    pkg = ["billing", "catalog", "search", "users"][i % 4]
    w(f"mono/packages/{pkg}/src/unit_{i:04d}.ts", f"export function unit{i}(x: number) {{ return x + {i}; }}\n")
w("mono/packages/billing/src/ledger.ts", "export class InvoiceLedger {\n  entries = [];\n}\n")
w("mono/packages/users/src/uses.ts", "import { InvoiceLedger } from '../../billing/src/ledger';\nnew InvoiceLedger();\n")
PY
