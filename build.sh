#!/bin/sh
# Build bloodgrep from source. Requires Blood 0.0.22 (pinned) and Clang 16+.
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood:$HOME/.blood/bin:$PATH"
blood build bloodgrep.main --release -o ./bloodgrep
echo "built ./bloodgrep"
