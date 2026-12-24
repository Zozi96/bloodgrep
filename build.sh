#!/bin/sh
# Build spoor from source. Requires Blood 0.0.22 (pinned) and Clang 16+.
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood:$HOME/.blood/bin:$PATH"
blood build spoor.main --release -o ./spoor
echo "built ./spoor"
