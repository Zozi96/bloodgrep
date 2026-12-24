#!/bin/sh
# bloodgrep CLI integration tests. Usage: tests/test_cli.sh [./bloodgrep]
# Exercises scan semantics on the small fixture, exit codes, JSON shape,
# and the indexed path end-to-end (freshness without a manual reindex,
# incremental index, status, drop) on a generated 2,100-file repo.
set -u
TRI="${1:-./bloodgrep}"
WORK="$(mktemp -d)"
export BLOODGREP_RUNTIME_DIR="$WORK/rt"
trap '"$TRI" daemon stop >/dev/null 2>&1 || true; rm -rf "$WORK"' EXIT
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
"$TRI" mcp --timeout 0 </dev/null >/dev/null 2>&1; RC=$?
check "bad mcp timeout exit 2" 2 "$RC"
OUT="$(printf '{"id":1,"method":"ping"}' | "$TRI" mcp 2>/dev/null)"; RC=$?
check "mcp exit 0 when the last line has no newline" 0 "$RC"
contains "mcp answers a last line with no newline" "$OUT" '"result":{}'
ERR="$("$TRI" search 'ab(?=c)' "$SMALL" 2>&1 >/dev/null)"; RC=$?
check "refused pattern exit 2" 2 "$RC"
contains "refusal names the pattern bytes" "$ERR" "from=2 to=5"
ERR="$("$TRI" search -i 'ab(?=c)' "$SMALL" 2>&1 >/dev/null)"
contains "refusal bytes do not move under -i" "$ERR" "from=2 to=5"

JSON="$("$TRI" search BLOODGREP_NEEDLE "$SMALL" --json --budget 0 2>/dev/null)"
echo "$JSON" | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["total_files"]>=5, d; assert d["examined_files"]>=6, d' \
    && say "ok   json shape" || { say "FAIL json shape: $JSON"; FAIL=1; }

OUT="$("$TRI" search BLOODGREP_NEEDLE "$SMALL" --files-only --max-files 2 2>/dev/null)"
contains "files-only says what the file cap leaves out" "$(printf '%s\n' "$OUT" | tail -1)" "omitted matches across"
lacks "files-only with room for all has no notice" "$("$TRI" search BLOODGREP_NEEDLE "$SMALL" --files-only 2>/dev/null)" "omitted"
contains "a scan of a small repo is declared" "$("$TRI" search BLOODGREP_NEEDLE "$SMALL" 2>&1 >/dev/null)" "bloodgrep: scanning ("
printf '%03000000d\n' 0 > "$WORK/slow.txt"; mkdir "$WORK/slow"; mv "$WORK/slow.txt" "$WORK/slow/a.txt"; : > "$WORK/slow/b.txt"
"$TRI" search '(?:\w??){4000}[~%]' "$WORK/slow" >/dev/null 2>"$WORK/err" & SLOW=$!
sleep 1; kill -0 "$SLOW" 2>/dev/null; check "slow search is still running" 0 "$?"
contains "a scan is declared before it is over" "$(cat "$WORK/err")" "bloodgrep: scanning ("
kill "$SLOW" 2>/dev/null; wait "$SLOW" 2>/dev/null
"$TRI" search BLOODGREP_NEEDLE "$SMALL" --scan --index >/dev/null 2>"$WORK/err"; RC=$?
check "--scan with --index exit 2" 2 "$RC"
contains "--scan with --index conflict is explained" "$(cat "$WORK/err")" "--scan and --index"
"$TRI" search BLOODGREP_NEEDLE "$SMALL" --index --scan >/dev/null 2>&1; RC=$?
check "--index with --scan exit 2" 2 "$RC"

# one path per command: a second positional is a usage error, not "last wins"
for CMD in index status drop; do
    ERR="$("$TRI" $CMD "$SMALL" "$WORK/small" 2>&1 >/dev/null)"; RC=$?
    check "$CMD extra positional exit 2" 2 "$RC"
    contains "$CMD extra positional is explained" "$ERR" "unexpected argument"
done

# a missing search root is a usage error, never an empty result (text or JSON)
ERR="$("$TRI" search BLOODGREP_NEEDLE "$WORK/nowhere-search" 2>&1 >/dev/null)"; RC=$?
check "search of a missing folder exit 2" 2 "$RC"
contains "search of a missing folder is explained" "$ERR" "no folder at $WORK/nowhere-search"
OUT="$("$TRI" search BLOODGREP_NEEDLE "$WORK/nowhere-search" --json 2>"$WORK/err")"; RC=$?
check "search --json of a missing folder exit 2" 2 "$RC"
check "search --json of a missing folder emits no JSON" "" "$OUT"
contains "search --json of a missing folder is explained" "$(cat "$WORK/err")" "no folder at $WORK/nowhere-search"
[ ! -e "$WORK/nowhere-search" ] && say "ok   missing search folder is not created" || { say "FAIL missing search folder created"; FAIL=1; }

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
[ -f "$BIG/.bloodgrep/base.bgi" ] && say "ok   index file inside repo" || { say "FAIL index file missing"; FAIL=1; }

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

# a copied repo does not trust the index it came with, and `index` repairs it
cp -Rp "$BIG" "$WORK/copy"
contains "copied index is refused" "$("$TRI" search BLOODGREP_NEW_NEEDLE "$WORK/copy" --index 2>&1)" "index was built for another folder"
contains "copied index is rebuilt" "$("$TRI" index "$WORK/copy" 2>&1)" "rebuilt from scratch"
check "copied index is used afterwards" "" "$("$TRI" search BLOODGREP_NEW_NEEDLE "$WORK/copy" --index 2>&1 >/dev/null)"

# two runs at once: one waits for the other, and neither spoils the index
"$TRI" index "$BIG" --rebuild >/dev/null 2>&1 & FIRST=$!
"$TRI" index "$BIG" --rebuild >/dev/null 2>&1; RC=$?
check "second of two index runs exit 0" 0 "$RC"
wait "$FIRST"; RC=$?
check "first of two index runs exit 0" 0 "$RC"
check "index is used after two runs" "" "$("$TRI" search BLOODGREP_NEW_NEEDLE "$BIG" --index 2>&1 >/dev/null)"

"$TRI" drop "$BIG" >/dev/null 2>&1; RC=$?
check "drop exit 0" 0 "$RC"
[ ! -e "$BIG/.bloodgrep" ] && say "ok   drop removes everything" || { say "FAIL drop left files"; FAIL=1; }
"$TRI" status "$BIG" >/dev/null 2>&1; RC=$?
check "status exit 1 without index" 1 "$RC"

# ---- the index knows files however the repo path is spelled ----
mkdir -p "$WORK/spell/sub"
printf 'BLOODGREP_SPELL_NEEDLE\n' > "$WORK/spell/sub/a.txt"
printf '\000BLOODGREP_SPELL_NEEDLE\n' > "$WORK/spell/b.bin"
printf 'BLOODGREP_SPELL_NEEDLE\n' > "$WORK/spell/locked.txt"
chmod 000 "$WORK/spell/locked.txt"
TRI_ABS="$(cd "$(dirname "$TRI")" && pwd)/$(basename "$TRI")"
(cd "$WORK/spell" && "$TRI_ABS" index . >/dev/null 2>&1)
STATUS="$("$TRI" status "$WORK/spell" 2>/dev/null)"
contains "binary file is remembered" "$STATUS" "files: 2 (1 binary), 0 stale entries"
contains "only the unreadable file is pending" "$STATUS" "pending: +1 new, ~0 changed, -0 gone (2 unchanged)"
chmod 644 "$WORK/spell/locked.txt"
OUT="$("$TRI" search BLOODGREP_SPELL_NEEDLE "$WORK/spell/." --index 2>"$WORK/err")"
contains "file made readable is found" "$OUT" "locked.txt"
contains "indexed file is found" "$OUT" "a.txt"
lacks "binary file is not reported" "$OUT" "b.bin"
check "another spelling uses the index" "" "$(cat "$WORK/err")"
"$TRI" index "$WORK/spell/sub/.." >/dev/null 2>&1
contains "nothing left to index" "$("$TRI" index "$WORK/spell" 2>&1)" "index up to date: 3 files unchanged"

# searches that run at the same time never make `index` fail
for _ in 1 2 3; do
    (while [ ! -e "$WORK/stop" ]; do "$TRI" search BLOODGREP_SPELL_NEEDLE "$WORK/spell" --index >/dev/null 2>&1; done) &
done
I=0; FAILED=0
while [ "$I" -lt 150 ]; do
    I=$((I + 1)); printf 'edit %s\n' "$I" > "$WORK/spell/edited.txt"
    "$TRI" index "$WORK/spell" >/dev/null 2>&1 || FAILED=$((FAILED + 1))
done
: > "$WORK/stop"; wait
check "index runs that failed beside searches" 0 "$FAILED"

# nor do runs that drop the index meanwhile
(while [ ! -e "$WORK/stop2" ]; do "$TRI" drop "$WORK/spell" >/dev/null 2>&1; done) &
(while [ ! -e "$WORK/stop2" ]; do "$TRI" index "$WORK/spell" >/dev/null 2>&1; done) &
I=0; FAILED=0
while [ "$I" -lt 150 ]; do
    I=$((I + 1)); "$TRI" index "$WORK/spell" >/dev/null 2>&1 || FAILED=$((FAILED + 1))
done
: > "$WORK/stop2"; wait
check "index runs that failed beside drops" 0 "$FAILED"
"$TRI" index "$WORK/spell" >/dev/null 2>&1

chmod a-w "$WORK/spell/.bloodgrep"
"$TRI" drop "$WORK/spell" >/dev/null 2>&1; RC=$?
check "drop that cannot delete exit 1" 1 "$RC"
chmod u+w "$WORK/spell/.bloodgrep"

# a lock that must not be opened may be held by someone else
chmod 444 "$WORK/spell/.bloodgrep/lock"
"$TRI" index "$WORK/spell" >/dev/null 2>&1; RC=$?
check "index with a foreign lock exit 1" 1 "$RC"
[ -e "$WORK/spell/.bloodgrep/lock" ] && [ ! -w "$WORK/spell/.bloodgrep/lock" ] && say "ok   foreign lock is kept" || { say "FAIL foreign lock was replaced"; FAIL=1; }
chmod 644 "$WORK/spell/.bloodgrep/lock"

# an index that cannot be looked at is not a missing one
chmod 000 "$WORK/spell/.bloodgrep"
lacks "status of an unreadable .bloodgrep" "$("$TRI" status "$WORK/spell" 2>&1)" "no index"
"$TRI" drop "$WORK/spell" >/dev/null 2>&1; RC=$?
check "drop of an unreadable .bloodgrep exit 1" 1 "$RC"
chmod 755 "$WORK/spell/.bloodgrep"

# an index cannot vouch for a folder whose full path is unknown
mkdir -p "$WORK/closed/repo"
printf 'BLOODGREP_CLOSED_NEEDLE\n' > "$WORK/closed/repo/a.txt"
"$TRI" index "$WORK/closed/repo" >/dev/null 2>&1
OUT="$(cd "$WORK/closed/repo" && chmod 000 "$WORK/closed" && "$TRI_ABS" search BLOODGREP_CLOSED_NEEDLE . --index 2>&1)"
chmod 755 "$WORK/closed"
contains "index with a made-up folder hides nothing" "$OUT" "a.txt"
contains "unknown full path is explained" "$OUT" "cannot tell the full path"

# a .bloodgrep that links elsewhere is left alone
mkdir -p "$WORK/shipped" "$WORK/outside"
printf 'BLOODGREP_LINK_NEEDLE\n' > "$WORK/shipped/a.txt"
printf 'precious' > "$WORK/outside/base.bgi"
ln -s "$WORK/outside" "$WORK/shipped/.bloodgrep"
"$TRI" index "$WORK/shipped" >/dev/null 2>&1; RC=$?
check "index through a link exit 1" 1 "$RC"
"$TRI" drop "$WORK/shipped" >/dev/null 2>&1; RC=$?
check "drop through a link exit 1" 1 "$RC"
check "file behind the link is untouched" "precious" "$(cat "$WORK/outside/base.bgi")"
contains "search beside a link scans" "$("$TRI" search BLOODGREP_LINK_NEEDLE "$WORK/shipped" --index 2>/dev/null)" "a.txt"

# nor is a file that an unpacked archive linked under an index's names
mkdir "$WORK/unpacked"
printf 'BLOODGREP_TAR_NEEDLE\n' > "$WORK/unpacked/a.txt"
"$TRI" index "$WORK/unpacked" >/dev/null 2>&1
printf 'my notes\n' > "$WORK/notes.txt"
for MODE in hard sym; do
    rm -f "$WORK/unpacked/.bloodgrep/delta.bgi"
    if [ "$MODE" = hard ]; then
        ln "$WORK/notes.txt" "$WORK/unpacked/.bloodgrep/delta.bgi"
    else
        ln -s "$WORK/notes.txt" "$WORK/unpacked/.bloodgrep/delta.bgi"
    fi
    contains "search beside a $MODE-linked delta.bgi scans" "$("$TRI" search BLOODGREP_TAR_NEEDLE "$WORK/unpacked" --index 2>/dev/null)" "a.txt"
    "$TRI" index "$WORK/unpacked" >/dev/null 2>&1; RC=$?
    check "index beside a $MODE-linked delta.bgi exit 0" 0 "$RC"
    check "file $MODE-linked as delta.bgi is untouched" "my notes" "$(cat "$WORK/notes.txt")"
done
check "index is used once the links are gone" "" "$("$TRI" search BLOODGREP_TAR_NEEDLE "$WORK/unpacked" --index 2>&1 >/dev/null)"

# names cannot pass for lines of output, whichever command prints them
ODD="$WORK/odd
root: forged"
mkdir "$ODD"
printf 'BLOODGREP_ODD_NEEDLE\rforged\n' > "$ODD/scope: 9 examined, 0 matched"
for CMD in "status" "search BLOODGREP_ODD_NEEDLE --index" "index" "index" "index --rebuild" "status" "search BLOODGREP_ODD_NEEDLE" "drop" "drop" "nonsense"; do
    lacks "'$CMD' keeps an odd root on one line" "$("$TRI" $CMD "$ODD" 2>&1 | tr '\r' '\n' | grep '^root: forged\|^forged')" "forged"
done
OUT="$(cd "$ODD" && "$TRI_ABS" search BLOODGREP_ODD_NEEDLE 2>/dev/null)"
check "a file name like a scope line gets ./" "./scope: 9 examined, 0 matched (1 matches)" "$(printf '%s\n' "$OUT" | head -1)"

"$TRI" index "$WORK/nowhere" >/dev/null 2>&1; RC=$?
check "index of a missing folder exit 1" 1 "$RC"
[ ! -e "$WORK/nowhere" ] && say "ok   missing folder is not created" || { say "FAIL missing folder created"; FAIL=1; }

# ---- uninstall (always against copies inside $WORK, never $TRI) ----
"$TRI" uninstall --bogus >/dev/null 2>&1; RC=$?
check "uninstall bad option exit 2" 2 "$RC"
"$TRI" uninstall extra >/dev/null 2>&1; RC=$?
check "uninstall extra arg exit 2" 2 "$RC"

mkdir -p "$WORK/un/real" "$WORK/un/path" "$WORK/un/other" "$WORK/un/home"
cp "$TRI" "$WORK/un/real/bloodgrep"
chmod +x "$WORK/un/real/bloodgrep"
ln -s "$WORK/un/real/bloodgrep" "$WORK/un/path/bloodgrep"
printf 'foreign\n' > "$WORK/un/other/bloodgrep"

OUT="$(PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/bloodgrep" uninstall --dry-run 2>"$WORK/err")"; RC=$?
check "uninstall --dry-run exit 0" 0 "$RC"
contains "uninstall --dry-run lists symlink" "$OUT" "would remove symlink:"
contains "uninstall --dry-run lists binary" "$OUT" "would remove binary:"
contains "uninstall --dry-run notes foreign file" "$(cat "$WORK/err")" "different file"
[ -L "$WORK/un/path/bloodgrep" ] && [ -f "$WORK/un/real/bloodgrep" ] && [ -f "$WORK/un/other/bloodgrep" ] \
    && say "ok   uninstall --dry-run leaves everything intact" || { say "FAIL uninstall --dry-run deleted files"; FAIL=1; }

ERR="$(PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/bloodgrep" uninstall </dev/null 2>&1 >/dev/null)"; RC=$?
check "uninstall non-TTY without --yes exit 1" 1 "$RC"
contains "uninstall non-TTY hints --yes" "$ERR" "--yes"
[ -L "$WORK/un/path/bloodgrep" ] && [ -f "$WORK/un/real/bloodgrep" ] \
    && say "ok   uninstall non-TTY leaves files intact" || { say "FAIL uninstall non-TTY deleted files"; FAIL=1; }

chmod a-w "$WORK/un/path"
PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/bloodgrep" uninstall --yes >/dev/null 2>&1; RC=$?
chmod u+w "$WORK/un/path"
check "uninstall with read-only symlink dir exit 1" 1 "$RC"
[ -L "$WORK/un/path/bloodgrep" ] && [ -f "$WORK/un/real/bloodgrep" ] \
    && say "ok   uninstall keeps binary when symlink removal fails" || { say "FAIL uninstall removed binary after symlink failure"; FAIL=1; }

PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/bloodgrep" uninstall --yes >/dev/null 2>&1; RC=$?
check "uninstall --yes via symlink exit 0" 0 "$RC"
[ ! -e "$WORK/un/path/bloodgrep" ] && [ ! -L "$WORK/un/path/bloodgrep" ] && [ ! -e "$WORK/un/real/bloodgrep" ] \
    && say "ok   uninstall --yes removes symlink and binary" || { say "FAIL uninstall --yes left files"; FAIL=1; }
check "uninstall leaves foreign file untouched" "foreign" "$(cat "$WORK/un/other/bloodgrep")"

mkdir -p "$WORK/un_short/real" "$WORK/un_short/path"
cp "$TRI" "$WORK/un_short/real/bloodgrep"
chmod +x "$WORK/un_short/real/bloodgrep"
ln -s "$WORK/un_short/real/bloodgrep" "$WORK/un_short/path/bloodgrep"
PATH="$WORK/un_short/path:$PATH" HOME="$WORK/un/home" "$WORK/un_short/path/bloodgrep" uninstall -y >/dev/null 2>&1; RC=$?
check "uninstall -y via symlink exit 0" 0 "$RC"
[ ! -e "$WORK/un_short/path/bloodgrep" ] && [ ! -L "$WORK/un_short/path/bloodgrep" ] && [ ! -e "$WORK/un_short/real/bloodgrep" ] \
    && say "ok   uninstall -y removes symlink and binary" || { say "FAIL uninstall -y left files"; FAIL=1; }

ODD_UN="$WORK/un_odd
forged: line"
mkdir -p "$ODD_UN/real" "$ODD_UN/path"
cp "$TRI" "$ODD_UN/real/bloodgrep"
chmod +x "$ODD_UN/real/bloodgrep"
ln -s "$ODD_UN/real/bloodgrep" "$ODD_UN/path/bloodgrep"
OUT="$(PATH="$ODD_UN/path:$PATH" HOME="$WORK/un/home" "$ODD_UN/path/bloodgrep" uninstall --dry-run 2>&1)"
lacks "uninstall keeps odd dir on one line" "$(printf '%s\n' "$OUT" | grep '^forged: line')" "forged: line"

# ---- -l, daemon lifecycle, live watcher freshness, --no-daemon, --fresh, subdir, --hidden ----
OUT="$("$TRI" search BLOODGREP_NEEDLE "$SMALL" -l --max-files 2 2>/dev/null)"
lacks "-l has no match count" "$OUT" "matches)"
lacks "-l has no scope line" "$OUT" "scope:"
lacks "-l has no omitted notice" "$OUT" "omitted"

mkdir -p "$WORK/live/sub"
printf 'LIVE_INIT_TOK\n' > "$WORK/live/a.txt"
printf 'LIVE_KEEP_TOK\n' > "$WORK/live/keep.txt"
printf 'LIVE_SUB_TOK\n' > "$WORK/live/sub/s.txt"
printf 'LIVE_SUB_EXISTING_TOK\n' > "$WORK/live/sub/existing.txt"
"$TRI" index "$WORK/live" >/dev/null 2>&1; RC=$?
check "live index exit 0" 0 "$RC"
DSTAT="$("$TRI" daemon status 2>/dev/null)"; RC=$?
check "daemon status exit 0 when running" 0 "$RC"
contains "daemon status lists live repo" "$DSTAT" "live"
contains "daemon search finds initial file" "$("$TRI" search LIVE_INIT_TOK "$WORK/live" -l 2>/dev/null)" "a.txt"

# Parent-index discovery & subdir display parity vs --scan
SUB_D="$("$TRI" search LIVE_SUB_TOK "$WORK/live/sub" --json --budget 0 2>/dev/null)"
SUB_S="$("$TRI" search LIVE_SUB_TOK "$WORK/live/sub" --scan --json --budget 0 2>/dev/null)"
check "subdir parent-index matches --scan" "$SUB_S" "$SUB_D"

# Live edits seen immediately via daemon watcher without --fresh or reindex
printf 'LIVE_EDIT_TOK\n' > "$WORK/live/a.txt"
printf 'LIVE_NEW_TOK\n' > "$WORK/live/b.txt"
rm "$WORK/live/sub/s.txt"
sleep 0.05
contains "daemon watcher sees modified file" "$("$TRI" search LIVE_EDIT_TOK "$WORK/live" -l 2>/dev/null)" "a.txt"
contains "daemon watcher sees created file" "$("$TRI" search LIVE_NEW_TOK "$WORK/live" -l 2>/dev/null)" "b.txt"
"$TRI" search LIVE_SUB_TOK "$WORK/live" -l >/dev/null 2>&1; RC=$?
check "daemon watcher drops deleted file" 1 "$RC"

# --no-daemon reads disk segments without walking; --fresh catches unpersisted edits
contains "--no-daemon reads disk base.bgi" "$("$TRI" search LIVE_KEEP_TOK "$WORK/live" -l --no-daemon 2>/dev/null)" "keep.txt"
contains "--fresh finds live file" "$("$TRI" search LIVE_NEW_TOK "$WORK/live" -l --no-daemon --fresh 2>/dev/null)" "b.txt"

# --hidden degrades explicitly to scan
ERR="$("$TRI" search LIVE_EDIT_TOK "$WORK/live" --hidden -l 2>&1 >/dev/null)"
contains "--hidden declares scanning" "$ERR" "bloodgrep: scanning ("

# daemon stop flushes dirty overlay to delta.bgi and cleans up cleanly
"$TRI" daemon stop >/dev/null 2>&1; RC=$?
check "daemon stop exit 0" 0 "$RC"
"$TRI" daemon status >/dev/null 2>&1; RC=$?
check "daemon status exit 1 after stop" 1 "$RC"
contains "--no-daemon sees modified edit flushed on daemon stop" "$("$TRI" search LIVE_EDIT_TOK "$WORK/live" -l --no-daemon 2>/dev/null)" "a.txt"
contains "--no-daemon sees created file flushed on daemon stop" "$("$TRI" search LIVE_NEW_TOK "$WORK/live" -l --no-daemon 2>/dev/null)" "b.txt"

# --fresh from a subdirectory with --no-daemon finds unindexed new file (issue #2)
printf 'LIVE_FRESH_SUB_TOK\nLIVE_KEEP_TOK\n' > "$WORK/live/sub/fresh_sub.txt"
"$TRI" search LIVE_FRESH_SUB_TOK "$WORK/live/sub" -l --no-daemon >/dev/null 2>&1; RC=$?
check "--no-daemon without --fresh misses unindexed subdir file" 1 "$RC"
OUT="$("$TRI" search LIVE_FRESH_SUB_TOK "$WORK/live/sub" -l --no-daemon --fresh 2>"$WORK/err")"; RC=$?
check "--no-daemon --fresh subdir exit 0" 0 "$RC"
contains "--no-daemon --fresh subdir finds new file" "$OUT" "fresh_sub.txt"
check "--no-daemon --fresh subdir uses the index" "" "$(cat "$WORK/err")"
OUT="$(cd "$WORK/live/sub" && "$TRI_ABS" search LIVE_FRESH_SUB_TOK . -l --no-daemon --fresh 2>/dev/null)"; RC=$?
check "--no-daemon --fresh dot-subdir exit 0" 0 "$RC"
contains "--no-daemon --fresh dot-subdir finds new file" "$OUT" "fresh_sub.txt"
python3 - "$TRI" "$WORK/live/sub" <<'PYEOF' && say "ok   parity daemon==no-daemon+fresh==scan (subdir)" || { say "FAIL parity daemon==no-daemon+fresh==scan (subdir)"; FAIL=1; }
import subprocess,sys,json
tri,sub=sys.argv[1],sys.argv[2]
for pat in ("LIVE_FRESH_SUB_TOK", "LIVE_SUB_EXISTING_TOK"):
    def run(extra):
        p=subprocess.run([tri,"search",pat,sub,"--json","--budget","0"]+extra,capture_output=True,text=True)
        d=json.loads(p.stdout)
        return (sorted((f["path"],f["total_matches"]) for f in d["files"]), d["examined_files"])
    assert run([])==run(["--no-daemon","--fresh"])==run(["--scan"]), pat
PYEOF
rm -f "$WORK/live/sub/fresh_sub.txt"
"$TRI" daemon stop >/dev/null 2>&1 || true

# ---- v0.2.0 harness additions: `--` separator, legacy index, parity ----
printf 'code -dash-leading-token here\n' > "$WORK/small/dashlead.txt"
OUT="$("$TRI" search --scan -- "-dash-leading-token" "$WORK/small" 2>/dev/null)"; RC=$?
check "-- separator leading-dash exit 0" 0 "$RC"
contains "-- separator leading-dash finds file" "$OUT" "dashlead.txt"
OUT="$("$TRI" search "[-]dash-leading-token" "$WORK/small" --scan 2>/dev/null)"
contains "bracket leading-dash finds file" "$OUT" "dashlead.txt"
mkdir -p "$WORK/legacy/.bloodgrep"; printf 'not a sqlite db' > "$WORK/legacy/.bloodgrep/index.db"; printf 'LEGACY_TOK\n' > "$WORK/legacy/a.txt"
OUT="$("$TRI" search LEGACY_TOK "$WORK/legacy" --no-daemon 2>/dev/null)"; RC=$?
check "legacy v0.1.x index.db does not crash" 0 "$RC"
contains "legacy index falls back and finds" "$OUT" "a.txt"
# daemon directory rename: old path must disappear, new path must serve (Opus H2)
mkdir -p "$WORK/live/d1"; printf 'RENAME_TOK\n' > "$WORK/live/d1/f.txt"
"$TRI" index "$WORK/live" >/dev/null 2>&1
contains "daemon finds file before rename" "$("$TRI" search RENAME_TOK "$WORK/live" -l 2>/dev/null)" "d1/f.txt"
mv "$WORK/live/d1" "$WORK/live/d2"; sleep 0.2
OUT="$("$TRI" search RENAME_TOK "$WORK/live" -l 2>/dev/null)"
contains "daemon finds file under renamed dir" "$OUT" "d2/f.txt"
lacks "daemon drops old renamed path" "$OUT" "d1/f.txt"
# watcher must not ignore build/ (indexer includes it) (Opus H3)
mkdir -p "$WORK/live/build"; printf 'BUILDTOK_V1\n' > "$WORK/live/build/c.txt"
"$TRI" index "$WORK/live" >/dev/null 2>&1
printf 'BUILDTOK_V2\n' > "$WORK/live/build/c.txt"; sleep 0.2
contains "daemon sees edit under build/" "$("$TRI" search BUILDTOK_V2 "$WORK/live" -l 2>/dev/null)" "build/c.txt"
"$TRI" search BUILDTOK_V1 "$WORK/live" -l >/dev/null 2>&1; RC=$?
check "daemon drops stale build/ content" 1 "$RC"
"$TRI" daemon stop >/dev/null 2>&1 || true
# setup must never overwrite a config it cannot decode (Opus H1)
IH="$WORK/ihome2"; mkdir -p "$IH/.codex"
printf 'model = "x"\n# caf\351 marker\n' > "$IH/.codex/config.toml"
BEFORE="$(sha256sum < "$IH/.codex/config.toml" 2>/dev/null || shasum -a 256 < "$IH/.codex/config.toml")"
HOME="$IH" BLOODGREP_STATE_DIR="$WORK/istate2" "$TRI" setup --agent codex >/dev/null 2>&1 || true
AFTER="$(sha256sum < "$IH/.codex/config.toml" 2>/dev/null || shasum -a 256 < "$IH/.codex/config.toml")"
check "setup leaves undecodable config untouched" "$BEFORE" "$AFTER"

# parity: daemon (default) == --no-daemon == --scan on the live repo (JSON, sorted)
python3 - "$TRI" "$WORK/live" <<'PYEOF' && say "ok   parity daemon==no-daemon==scan (live repo)" || { say "FAIL parity daemon==no-daemon==scan"; FAIL=1; }
import subprocess,sys,json
tri,repo=sys.argv[1],sys.argv[2]
def run(extra):
    p=subprocess.run([tri,"search","LIVE_KEEP_TOK",repo,"--json","--budget","0"]+extra,capture_output=True,text=True)
    d=json.loads(p.stdout); return sorted((f["path"],f["total_matches"]) for f in d["files"])
assert run([])==run(["--no-daemon"])==run(["--scan"])
PYEOF

# daemon idle-connection flood + slowloris + oversized header hardening (issue #4)
python3 - "$TRI" "$WORK/live" "$BLOODGREP_RUNTIME_DIR/daemon.info" <<'PYEOF' && say "ok   daemon resists idle/slowloris/oversized flood (issue #4)" || { say "FAIL daemon idle/slowloris/oversized flood"; FAIL=1; }
import socket,struct,subprocess,sys,time
tri,repo,info_path=sys.argv[1],sys.argv[2],sys.argv[3]
parts=open(info_path).read().strip().split("\t")
port=int(parts[2])
hostile=[]
try:
    for _ in range(12):
        s=socket.create_connection(("127.0.0.1",port),timeout=2)
        hostile.append(s)
    for _ in range(2):
        s=socket.create_connection(("127.0.0.1",port),timeout=2)
        s.sendall(b"\x21\x00")
        hostile.append(s)
    s_big=socket.create_connection(("127.0.0.1",port),timeout=2)
    s_big.sendall(struct.pack("<I",128*1024*1024))
    hostile.append(s_big)

    t0=time.monotonic()
    p1=subprocess.run([tri,"daemon","status"],capture_output=True,text=True,timeout=5)
    assert p1.returncode==0, (p1.returncode,p1.stdout,p1.stderr)
    assert (time.monotonic()-t0)<4.0

    t1=time.monotonic()
    p2=subprocess.run([tri,"search","LIVE_KEEP_TOK",repo,"-l"],capture_output=True,text=True,timeout=5)
    assert p2.returncode==0 and "keep.txt" in p2.stdout, (p2.returncode,p2.stdout,p2.stderr)
    assert (time.monotonic()-t1)<4.0
finally:
    for s in hostile:
        try: s.close()
        except OSError: pass
PYEOF

# wedged daemon client deadline + session-start recovery (issue #4)
python3 - "$TRI" "$WORK/live" "$WORK/rt_wedged" <<'PYEOF' && say "ok   client deadlines recover from wedged daemon (issue #4)" || { say "FAIL client deadlines against wedged daemon"; FAIL=1; }
import json,os,socket,subprocess,sys,threading,time
tri,repo,rt=sys.argv[1],sys.argv[2],sys.argv[3]
os.makedirs(rt,exist_ok=True)
ver=subprocess.run([tri,"--version"],capture_output=True,text=True,check=True).stdout.strip().split()[-1]
srv=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
srv.bind(("127.0.0.1",0))
srv.listen(16)
srv.settimeout(0.2)
port=srv.getsockname()[1]
stop=threading.Event()
held=[]
def accept_loop():
    while not stop.is_set():
        try:
            c,_=srv.accept()
            held.append(c)
        except socket.timeout:
            pass
        except OSError:
            break
th=threading.Thread(target=accept_loop,daemon=True)
th.start()
env=os.environ.copy()
env["BLOODGREP_RUNTIME_DIR"]=rt
try:
    with open(os.path.join(rt,"daemon.info"),"w") as f:
        f.write(f"{ver}\t999999\t{port}\t{'00'*32}\t256\n")
    t0=time.monotonic()
    p1=subprocess.run([tri,"daemon","status"],capture_output=True,text=True,env=env,timeout=5)
    assert p1.returncode==1 and "not running" in p1.stdout, (p1.returncode,p1.stdout,p1.stderr)
    assert (time.monotonic()-t0)<5.0

    t1=time.monotonic()
    p2=subprocess.run([tri,"hook","session-start","--agent","claude"],input=json.dumps({"cwd":repo}),capture_output=True,text=True,env=env,timeout=8)
    assert p2.returncode==0, (p2.returncode,p2.stdout,p2.stderr)
    assert (time.monotonic()-t1)<8.0
finally:
    subprocess.run([tri,"daemon","stop"],capture_output=True,env=env,timeout=5)
    stop.set()
    srv.close()
    for c in held:
        try: c.close()
        except OSError: pass
    th.join(timeout=2)
PYEOF

if [ "$FAIL" = 0 ]; then say "ALL CLI TESTS PASSED"; else say "CLI TESTS FAILED"; exit 1; fi
