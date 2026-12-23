#!/bin/sh
# bloodgrep CLI integration tests. Usage: tests/test_cli.sh [./bloodgrep]
# Exercises scan semantics on the small fixture, exit codes, JSON shape,
# and the indexed path end-to-end (freshness without a manual reindex,
# incremental index, status, drop) on a generated 2,100-file repo.
set -u
TRI="${1:-./bloodgrep}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
FAIL=0
say() { printf '%s\n' "$*"; }
check() { # check <label> <expected> <actual>
    if [ "$2" = "$3" ]; then say "ok   $1"; else say "FAIL $1: expected [$2] got [$3]"; FAIL=1; fi
}
contains() { # contains <label> <haystack> <needle>
    case "$2" in *"$3"*) say "ok   $1" ;; *) say "FAIL $1: missing [$3]"; FAIL=1 ;; esac
}
lacks() { # lacks <label> <haystack> <needle>
    case "$2" in *"$3"*) say "FAIL $1: should not contain [$3]"; FAIL=1 ;; *) say "ok   $1" ;; esac
}

python3 tests/gen_fixture.py "$WORK/small" >/dev/null
SMALL="$WORK/small"

OUT="$("$TRI" search BLOODGREP_NEEDLE "$SMALL" 2>/dev/null)"; RC=$?
check "scan exit 0 on match" 0 "$RC"
contains "needle in main.rs" "$OUT" "main.rs"
contains "needle in lib.rs" "$OUT" "lib.rs"
contains "needle in readme (UTF-8)" "$OUT" "readme.md"
contains "needle in keep.log (negation)" "$OUT" "keep.log"
contains "needle in spaced path" "$OUT" "file name.rs"
lacks "ignored dir excluded" "$OUT" "secret.rs"
lacks "ignored log excluded" "$OUT" "debug.log"
lacks "binary not examined" "$OUT" "blob.bin"

"$TRI" search ZZZ_ABSENT_TOKEN "$SMALL" >/dev/null 2>&1; RC=$?
check "no match exit 1" 1 "$RC"
"$TRI" search --bogus x "$SMALL" >/dev/null 2>&1; RC=$?
check "bad flag exit 2" 2 "$RC"
"$TRI" search >/dev/null 2>&1; RC=$?
check "missing pattern exit 2" 2 "$RC"

JSON="$("$TRI" search BLOODGREP_NEEDLE "$SMALL" --json --budget 0 2>/dev/null)"
echo "$JSON" | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["total_files"]>=5, d; assert d["examined_files"]>=6, d' \
    && say "ok   json shape" || { say "FAIL json shape: $JSON"; FAIL=1; }

# ---- non-ASCII file name ----
mkdir "$WORK/accent"
printf '// BLOODGREP_ACCENT_NEEDLE\n' > "$WORK/accent/año.rs"
"$TRI" index "$WORK/accent" >/dev/null 2>&1; RC=$?
check "index non-ASCII name exit 0" 0 "$RC"
for MODE in --index --scan; do
    OUT="$("$TRI" search BLOODGREP_ACCENT_NEEDLE "$WORK/accent" "$MODE" 2>/dev/null)"; RC=$?
    check "non-ASCII name $MODE exit 0" 0 "$RC"
    contains "non-ASCII name $MODE finds file" "$OUT" "año.rs"
done

# ---- indexed path on the big fixture ----
python3 tests/gen_fixture.py --big "$WORK/big" >/dev/null
BIG="$WORK/big"
"$TRI" index "$BIG" >/dev/null 2>&1; RC=$?
check "index exit 0" 0 "$RC"
[ -f "$BIG/.bloodgrep/index.db" ] && say "ok   index file inside repo" || { say "FAIL index file missing"; FAIL=1; }

OUT="$("$TRI" search BLOODGREP_NEEDLE_BIG "$BIG" --index 2>/dev/null)"; RC=$?
check "indexed search exit 0" 0 "$RC"
contains "indexed finds planted file" "$OUT" "file_1234.rs"
lacks "indexed respects gitignore" "$OUT" "skipped.rs"

# freshness: modify, add, delete AFTER indexing; no manual reindex
printf 'pub const LATE: &str = "BLOODGREP_LATE_NEEDLE";\n' >> "$BIG/pkg07/file_0707.rs"
printf '// BLOODGREP_NEW_NEEDLE\n' > "$BIG/pkg09/brand_new.rs"
rm "$BIG/pkg34/file_1234.rs"
OUT="$("$TRI" search BLOODGREP_LATE_NEEDLE "$BIG" --index 2>/dev/null)"
contains "freshness: modified file found" "$OUT" "file_0707.rs"
OUT="$("$TRI" search BLOODGREP_NEW_NEEDLE "$BIG" --index 2>/dev/null)"
contains "freshness: new file found" "$OUT" "brand_new.rs"
OUT="$("$TRI" search BLOODGREP_NEEDLE_BIG "$BIG" --index 2>/dev/null)"; RC=$?
check "freshness: deleted file gone (exit 1)" 1 "$RC"

# incremental index folds the changes in; status then reports clean
"$TRI" index "$BIG" >/dev/null 2>&1
STATUS="$("$TRI" status "$BIG" 2>/dev/null)"
contains "status pending zero after index" "$STATUS" "pending: +0 new, ~0 changed, -0 gone"

"$TRI" drop "$BIG" >/dev/null 2>&1; RC=$?
check "drop exit 0" 0 "$RC"
[ ! -f "$BIG/.bloodgrep/index.db" ] && say "ok   drop removes db" || { say "FAIL drop left db"; FAIL=1; }
"$TRI" status "$BIG" >/dev/null 2>&1; RC=$?
check "status exit 1 without index" 1 "$RC"

if [ "$FAIL" = 0 ]; then say "ALL CLI TESTS PASSED"; else say "CLI TESTS FAILED"; exit 1; fi
