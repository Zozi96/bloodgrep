#!/usr/bin/env bash
# Builds the repo the prompt talks about, in the current folder.
set -eu
python3 - <<'PY'
import os, subprocess
def w(p, t):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as f:
        f.write(t)
subprocess.run(["git", "init", "-q", "cli-app"], check=True)
w("cli-app/src/cmd.ts", 'export const FLAGS = ["--dry-run", "--verbose"];\n')
w("cli-app/src/runner.ts", 'if (args.includes("--dry-run")) return 0;\n')
w("cli-app/src/legacy.ts", 'const legacyFlag = "no--dry-run";\n')
w("cli-app/src/help.ts", 'export const HELP = "Run with dry-run mode enabled.";\n')
PY
