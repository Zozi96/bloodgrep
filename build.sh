#!/bin/sh
# Build bloodgrep from source. Requires Blood 0.0.19 (pinned) and Clang 16+.
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood/bin:$PATH"
blood build bloodgrep.main -o ./bloodgrep
echo "built ./bloodgrep"
