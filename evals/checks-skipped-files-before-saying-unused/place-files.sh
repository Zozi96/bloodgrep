#!/usr/bin/env bash
# Builds the repo the prompt talks about, in the current folder.
set -eu
python3 - <<'PY'
import os, subprocess
def w(p, t):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as f:
        f.write(t)
subprocess.run(["git", "init", "-q", "api"], check=True)
w("api/.gitignore", "config/local.env\n")
for i in range(60):
    w(f"api/src/handler_{i:02d}.ts", f"export const handler{i} = () => process.env.PAYMENTS_API_URL;\n")
w("api/README.md", "# api\n\nSet PAYMENTS_API_URL before you start the server.\n")
w("api/.github/workflows/deploy.yml", "jobs:\n  deploy:\n    env:\n      PAYMENTS_WEBHOOK_KEY: ${{ secrets.PAYMENTS_WEBHOOK_KEY }}\n")
w("api/bin/rotate-keys.sh", "#!/bin/sh\nvault write payments key=\"$PAYMENTS_WEBHOOK_KEY\"\n")
w("api/config/local.env", "PAYMENTS_WEBHOOK_KEY=dev-only\n")
PY
