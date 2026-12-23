#!/bin/sh
# Build triscope from source. Requires Blood 0.0.19 (pinned) and Clang 16+.
set -eu
cd "$(dirname "$0")"
export PATH="$HOME/.blood/bin:$PATH"
blood build triscope.main -o ./triscope
echo "built ./triscope"
