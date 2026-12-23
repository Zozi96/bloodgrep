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
ERR="$("$TRI" search 'ab(?=c)' "$SMALL" 2>&1 >/dev/null)"; RC=$?
check "refused pattern exit 2" 2 "$RC"
contains "refusal names the pattern bytes" "$ERR" "from=2 to=5"
ERR="$("$TRI" search -i 'ab(?=c)' "$SMALL" 2>&1 >/dev/null)"
contains "refusal bytes do not move under -i" "$ERR" "from=2 to=5"

JSON="$("$TRI" search BLOODGREP_NEEDLE "$SMALL" --json --budget 0 2>/dev/null)"
echo "$JSON" | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["total_files"]>=5, d; assert d["examined_files"]>=6, d' \
    && say "ok   json shape" || { say "FAIL json shape: $JSON"; FAIL=1; }

# a bad UTF-8 byte must not hide its line
mkdir "$WORK/latin"
printf 'caf\351 NEEDLE_LATIN\nplain NEEDLE_LATIN\nNEED\351LE_MID\n' > "$WORK/latin/latin1.txt"
total() { python3 -c 'import json,sys; print(json.loads(sys.stdin.buffer.read().decode("utf-8"))["total_matches"])'; }
check "Latin-1 line is searched" 2 "$("$TRI" search NEEDLE_LATIN "$WORK/latin" --json 2>/dev/null | total)"
check "bad byte inside a match" 1 "$("$TRI" search 'NEED.LE_MID' "$WORK/latin" --json 2>/dev/null | total)"

# ---- indexed path on the big fixture ----
python3 tests/gen_fixture.py --big "$WORK/big" >/dev/null
BIG="$WORK/big"
cat > "$BIG/pkg00/syntax.rs" <<'SRC'
fn xy_handler() {}
let Éfoo = 1;
fn main() {}
let foobar = 2;
let ABCD_x = 3;
// el AÑO nuevo
let KioskTask = 4;
let xAbar = 5;
SRC
cp "$WORK/latin/latin1.txt" "$BIG/pkg00/latin1.txt"
printf 'real \357\277\275 char\n' > "$BIG/pkg00/replacement.txt"
"$TRI" index "$BIG" >/dev/null 2>&1; RC=$?
check "index exit 0" 0 "$RC"
[ -f "$BIG/.bloodgrep/index.db" ] && say "ok   index file inside repo" || { say "FAIL index file missing"; FAIL=1; }

OUT="$("$TRI" search BLOODGREP_NEEDLE_BIG "$BIG" --index 2>/dev/null)"; RC=$?
check "indexed search exit 0" 0 "$RC"
contains "indexed finds planted file" "$OUT" "file_1234.rs"
lacks "indexed respects gitignore" "$OUT" "skipped.rs"

# the index must never hide a match a scan finds, whatever the syntax
same() { # same <label> <search args...>
    L="$1"; shift
    I="$("$TRI" search "$@" "$BIG" --index --json --budget 0 2>"$WORK/err")"; RC=$?
    check "index finds $L" 0 "$RC"
    check "index equals scan for $L" "$("$TRI" search "$@" "$BIG" --scan --json --budget 0 2>/dev/null)" "$I"
}
same "POSIX class" '[[:alpha:]]_handler'
same "Unicode property" '\p{Lu}foo'
same "word edges" '\<main\>'
same "extended mode" '(?x)foo bar'
same "hex escape" '\x{41}BCD'
same "unicode escape" '\u0041BCD'
same "accented ignore-case" -i 'año'
same "accented literal ignore-case" -F -i 'año'
same "ignore-case class intersection" -i '[ak&&[Ak]]bar'
same "ignore-case class with double negation" -i '[^[^ak][^Ak]]bar'
same "ignore-case whole word" -i -w 'kiosktask'
same "literal metacharacters" -F 'xy_handler() {}'
same "ignore-case word with many s and k" -i 'kiosktask'
same "ignore-case word with s and k" -i 'kiosk'
check "ignore-case word with s and k uses the index" "" "$(cat "$WORK/err")"
same "Latin-1 line" 'NEEDLE_LATIN'
check "Latin-1 line uses the index" "" "$(cat "$WORK/err")"
same "bad byte inside a match" 'NEED.LE_MID'
same "replacement character" "$(printf '\357\277\275')"
same "escaped replacement character" '\x{FFFD}'
same "literal replacement character" -F "$(printf 'caf\357\277\275 NEEDLE_LATIN')"
check "text around a replacement character uses the index" "" "$(cat "$WORK/err")"
same "replacement character as one branch" "$(printf 'KioskTask|\357\277\275')"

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
