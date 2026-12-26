#!/bin/sh
# spoor CLI integration tests. Usage: tests/test_cli.sh [./spoor]
# Exercises scan semantics on the small fixture, exit codes, JSON shape,
# and the indexed path end-to-end (freshness without a manual reindex,
# incremental index, status, drop) on a generated 2,100-file repo.
set -u
TRI="${1:-./spoor}"
WORK="$(mktemp -d)"
case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*) IS_WIN=1; WORK="$(cygpath -m "$WORK")" ;;
    *) IS_WIN=0 ;;
esac
export SPOOR_RUNTIME_DIR="$WORK/rt"
export SPOOR_CACHE_DIR="$WORK/cache"
trap '"$TRI" daemon stop >/dev/null 2>&1 || true; rm -rf "$WORK"' EXIT
FAIL=0
say() { printf '%s\n' "$*"; }
check() { # check <label> <expected> <actual>
    if [ "$2" = "$3" ]; then say "ok   $1"; else say "FAIL $1: expected [$2] got [$3]"; FAIL=1; fi
}
contains() { # contains <label> <haystack> <needle>
    case "$2" in *"$3"*) say "ok   $1" ;; *) say "FAIL $1: missing [$3]"; FAIL=1 ;; esac
}
# Linux queues an edit before the next search starts. macOS (FSEvents) reports
# it a moment later, so there a search gets up to 2 s to see it.
TRIES=1; [ "$(uname -s)" = Darwin ] && TRIES=40
live() { # live <exit code to wait for> <search args...>; sets OUT and RC
    WANT="$1"; shift; LEFT="$TRIES"
    while :; do
        OUT="$("$TRI" search "$@" 2>/dev/null)"; RC=$?; LEFT=$((LEFT - 1))
        if [ "$RC" -eq "$WANT" ] || [ "$LEFT" -le 0 ]; then return 0; fi
        sleep 0.05
    done
}
lacks() { # lacks <label> <haystack> <needle>
    case "$2" in *"$3"*) say "FAIL $1: should not contain [$3]"; FAIL=1 ;; *) say "ok   $1" ;; esac
}

python3 tests/gen_fixture.py "$WORK/small" >/dev/null
SMALL="$WORK/small"

OUT="$("$TRI" search SPOOR_NEEDLE "$SMALL" 2>/dev/null)"; RC=$?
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

JSON="$("$TRI" search SPOOR_NEEDLE "$SMALL" --json --budget 0 2>/dev/null)"
echo "$JSON" | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["total_files"]>=5, d; assert d["examined_files"]>=6, d' \
    && say "ok   json shape" || { say "FAIL json shape: $JSON"; FAIL=1; }

OUT="$("$TRI" search SPOOR_NEEDLE "$SMALL" --files-only --max-files 2 2>/dev/null)"
contains "files-only says what the file cap leaves out" "$(printf '%s\n' "$OUT" | tail -1)" "omitted matches across"
lacks "files-only with room for all has no notice" "$("$TRI" search SPOOR_NEEDLE "$SMALL" --files-only 2>/dev/null)" "omitted"
contains "a scan of a small repo is declared" "$("$TRI" search SPOOR_NEEDLE "$SMALL" 2>&1 >/dev/null)" "spoor: scanning ("
printf '%03000000d\n' 0 > "$WORK/slow.txt"; mkdir "$WORK/slow"; mv "$WORK/slow.txt" "$WORK/slow/a.txt"; : > "$WORK/slow/b.txt"
"$TRI" search '(?:\w??){4000}[~%]' "$WORK/slow" >/dev/null 2>"$WORK/err" & SLOW=$!
sleep 1; kill -0 "$SLOW" 2>/dev/null; check "slow search is still running" 0 "$?"
contains "a scan is declared before it is over" "$(cat "$WORK/err")" "spoor: scanning ("
kill "$SLOW" 2>/dev/null; wait "$SLOW" 2>/dev/null
"$TRI" search SPOOR_NEEDLE "$SMALL" --scan --index >/dev/null 2>"$WORK/err"; RC=$?
check "--scan with --index exit 2" 2 "$RC"
contains "--scan with --index conflict is explained" "$(cat "$WORK/err")" "--scan and --index"
"$TRI" search SPOOR_NEEDLE "$SMALL" --index --scan >/dev/null 2>&1; RC=$?
check "--index with --scan exit 2" 2 "$RC"

# one path per command: a second positional is a usage error, not "last wins"
for CMD in index status drop; do
    ERR="$("$TRI" $CMD "$SMALL" "$WORK/small" 2>&1 >/dev/null)"; RC=$?
    check "$CMD extra positional exit 2" 2 "$RC"
    contains "$CMD extra positional is explained" "$ERR" "unexpected argument"
done

# a missing search root is a usage error, never an empty result (text or JSON)
ERR="$("$TRI" search SPOOR_NEEDLE "$WORK/nowhere-search" 2>&1 >/dev/null)"; RC=$?
check "search of a missing folder exit 2" 2 "$RC"
contains "search of a missing folder is explained" "$ERR" "no folder at $WORK/nowhere-search"
OUT="$("$TRI" search SPOOR_NEEDLE "$WORK/nowhere-search" --json 2>"$WORK/err")"; RC=$?
check "search --json of a missing folder exit 2" 2 "$RC"
check "search --json of a missing folder emits no JSON" "" "$OUT"
contains "search --json of a missing folder is explained" "$(cat "$WORK/err")" "no folder at $WORK/nowhere-search"
[ ! -e "$WORK/nowhere-search" ] && say "ok   missing search folder is not created" || { say "FAIL missing search folder created"; FAIL=1; }

# ---- non-ASCII file name ----
mkdir "$WORK/accent"
printf '// SPOOR_ACCENT_NEEDLE\n' > "$WORK/accent/año.rs"
"$TRI" index "$WORK/accent" >/dev/null 2>&1; RC=$?
check "index non-ASCII name exit 0" 0 "$RC"
for MODE in --index --scan; do
    OUT="$("$TRI" search SPOOR_ACCENT_NEEDLE "$WORK/accent" "$MODE" 2>/dev/null)"; RC=$?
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
"$TRI" index --local "$BIG" >/dev/null 2>&1; RC=$?
check "index exit 0" 0 "$RC"
[ -f "$BIG/.spoor/base.bgi" ] && say "ok   index file inside repo" || { say "FAIL index file missing"; FAIL=1; }

OUT="$("$TRI" search SPOOR_NEEDLE_BIG "$BIG" --index 2>/dev/null)"; RC=$?
check "indexed search exit 0" 0 "$RC"
contains "indexed finds planted file" "$OUT" "file_1234.rs"
lacks "indexed respects gitignore" "$OUT" "skipped.rs"

# the results without what the search cost and which index it had
bare() { sed -E 's/,"freshness":\{[^}]*\},"usage":\{[^}]*\}\}$/}/'; }
# the index must never hide a match a scan finds, whatever the syntax
same() { # same <label> <search args...>
    L="$1"; shift
    I="$("$TRI" search "$@" "$BIG" --index --json --budget 0 2>"$WORK/err")"; RC=$?
    check "index finds $L" 0 "$RC"
    check "index equals scan for $L" "$("$TRI" search "$@" "$BIG" --scan --json --budget 0 2>/dev/null | bare)" "$(printf '%s\n' "$I" | bare)"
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
printf 'pub const LATE: &str = "SPOOR_LATE_NEEDLE";\n' >> "$BIG/pkg07/file_0707.rs"
printf '// SPOOR_NEW_NEEDLE\n' > "$BIG/pkg09/brand_new.rs"
rm "$BIG/pkg34/file_1234.rs"
live 0 SPOOR_LATE_NEEDLE "$BIG" --index
contains "freshness: modified file found" "$OUT" "file_0707.rs"
live 0 SPOOR_NEW_NEEDLE "$BIG" --index
contains "freshness: new file found" "$OUT" "brand_new.rs"
live 1 SPOOR_NEEDLE_BIG "$BIG" --index
check "freshness: deleted file gone (exit 1)" 1 "$RC"

# incremental index folds the changes in; status then reports clean
"$TRI" index "$BIG" >/dev/null 2>&1
STATUS="$("$TRI" status "$BIG" 2>/dev/null)"
contains "status pending zero after index" "$STATUS" "pending: +0 new, ~0 changed, -0 gone"

# a copied repo does not trust the index it came with, and `index` repairs it
cp -Rp "$BIG" "$WORK/copy"
contains "copied index is refused" "$("$TRI" search SPOOR_NEW_NEEDLE "$WORK/copy" --index 2>&1)" "index was built for another folder"
contains "copied index is rebuilt" "$("$TRI" index "$WORK/copy" 2>&1)" "rebuilt from scratch"
check "copied index is used afterwards" "" "$("$TRI" search SPOOR_NEW_NEEDLE "$WORK/copy" --index 2>&1 >/dev/null)"

# two runs at once: one waits for the other, and neither spoils the index
"$TRI" index "$BIG" --rebuild >/dev/null 2>&1 & FIRST=$!
"$TRI" index "$BIG" --rebuild >/dev/null 2>&1; RC=$?
check "second of two index runs exit 0" 0 "$RC"
wait "$FIRST"; RC=$?
check "first of two index runs exit 0" 0 "$RC"
check "index is used after two runs" "" "$("$TRI" search SPOOR_NEW_NEEDLE "$BIG" --index 2>&1 >/dev/null)"

"$TRI" drop "$BIG" >/dev/null 2>&1; RC=$?
check "drop exit 0" 0 "$RC"
[ ! -e "$BIG/.spoor" ] && say "ok   drop removes everything" || { say "FAIL drop left files"; FAIL=1; }
"$TRI" status "$BIG" >/dev/null 2>&1; RC=$?
check "status exit 1 without index" 1 "$RC"

# ---- the index knows files however the repo path is spelled ----
mkdir -p "$WORK/spell/sub"
printf 'SPOOR_SPELL_NEEDLE\n' > "$WORK/spell/sub/a.txt"
printf '\000SPOOR_SPELL_NEEDLE\n' > "$WORK/spell/b.bin"
printf 'SPOOR_SPELL_NEEDLE\n' > "$WORK/spell/locked.txt"
TRI_ABS="$(cd "$(dirname "$TRI")" && pwd)/$(basename "$TRI")"
if [ "$IS_WIN" = 0 ]; then
    chmod 000 "$WORK/spell/locked.txt"
    (cd "$WORK/spell" && "$TRI_ABS" index --local . >/dev/null 2>&1)
    STATUS="$("$TRI" status "$WORK/spell" 2>/dev/null)"
    contains "binary file is remembered" "$STATUS" "files: 2 (1 binary), 0 stale entries"
    contains "only the unreadable file is pending" "$STATUS" "pending: +1 new, ~0 changed, -0 gone (2 unchanged)"
    chmod 644 "$WORK/spell/locked.txt"
else
    say "skip unreadable-file chmod 000 check (POSIX-only)"
    (cd "$WORK/spell" && "$TRI_ABS" index --local . >/dev/null 2>&1)
fi
OUT="$("$TRI" search SPOOR_SPELL_NEEDLE "$WORK/spell/." --index 2>"$WORK/err")"
contains "file made readable is found" "$OUT" "locked.txt"
contains "indexed file is found" "$OUT" "a.txt"
lacks "binary file is not reported" "$OUT" "b.bin"
check "another spelling uses the index" "" "$(cat "$WORK/err")"
"$TRI" index "$WORK/spell/sub/.." >/dev/null 2>&1
contains "nothing left to index" "$("$TRI" index "$WORK/spell" 2>&1)" "index up to date: 3 files unchanged"

# searches that run at the same time never make `index` fail
for _ in 1 2 3; do
    (while [ ! -e "$WORK/stop" ]; do "$TRI" search SPOOR_SPELL_NEEDLE "$WORK/spell" --index >/dev/null 2>&1; done) &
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
(while [ ! -e "$WORK/stop2" ]; do "$TRI" index --local "$WORK/spell" >/dev/null 2>&1; done) &
I=0; FAILED=0
while [ "$I" -lt 150 ]; do
    I=$((I + 1)); "$TRI" index --local "$WORK/spell" >/dev/null 2>&1 || FAILED=$((FAILED + 1))
done
: > "$WORK/stop2"; wait
check "index runs that failed beside drops" 0 "$FAILED"
"$TRI" index --local "$WORK/spell" >/dev/null 2>&1

if [ "$IS_WIN" = 0 ]; then
    chmod a-w "$WORK/spell/.spoor"
    "$TRI" drop "$WORK/spell" >/dev/null 2>&1; RC=$?
    check "drop that cannot delete exit 1" 1 "$RC"
    chmod u+w "$WORK/spell/.spoor"

    # a lock that must not be opened may be held by someone else
    chmod 444 "$WORK/spell/.spoor/lock"
    "$TRI" index "$WORK/spell" >/dev/null 2>&1; RC=$?
    check "index with a foreign lock exit 1" 1 "$RC"
    [ -e "$WORK/spell/.spoor/lock" ] && [ ! -w "$WORK/spell/.spoor/lock" ] && say "ok   foreign lock is kept" || { say "FAIL foreign lock was replaced"; FAIL=1; }
    chmod 644 "$WORK/spell/.spoor/lock"

    # an index that cannot be looked at is not a missing one
    chmod 000 "$WORK/spell/.spoor"
    lacks "status of an unreadable .spoor" "$("$TRI" status "$WORK/spell" 2>&1)" "no index"
    "$TRI" drop "$WORK/spell" >/dev/null 2>&1; RC=$?
    check "drop of an unreadable .spoor exit 1" 1 "$RC"
    chmod 755 "$WORK/spell/.spoor"

    # an index cannot vouch for a folder whose full path is unknown
    mkdir -p "$WORK/closed/repo"
    printf 'SPOOR_CLOSED_NEEDLE\n' > "$WORK/closed/repo/a.txt"
    "$TRI" index --local "$WORK/closed/repo" >/dev/null 2>&1
    OUT="$(cd "$WORK/closed/repo" && chmod 000 "$WORK/closed" && "$TRI_ABS" search SPOOR_CLOSED_NEEDLE . --index 2>&1)"
    chmod 755 "$WORK/closed"
    contains "index with a made-up folder hides nothing" "$OUT" "a.txt"
    contains "unknown full path is explained" "$OUT" "cannot tell the full path"

    # a .spoor that links elsewhere is left alone
    mkdir -p "$WORK/shipped" "$WORK/outside"
    printf 'SPOOR_LINK_NEEDLE\n' > "$WORK/shipped/a.txt"
    printf 'precious' > "$WORK/outside/base.bgi"
    ln -s "$WORK/outside" "$WORK/shipped/.spoor"
    "$TRI" index "$WORK/shipped" >/dev/null 2>&1; RC=$?
    check "index through a link exit 1" 1 "$RC"
    "$TRI" drop "$WORK/shipped" >/dev/null 2>&1; RC=$?
    check "drop through a link exit 1" 1 "$RC"
    check "file behind the link is untouched" "precious" "$(cat "$WORK/outside/base.bgi")"
    contains "search beside a link scans" "$("$TRI" search SPOOR_LINK_NEEDLE "$WORK/shipped" --index 2>/dev/null)" "a.txt"

    # nor is a file that an unpacked archive linked under an index's names
    mkdir "$WORK/unpacked"
    printf 'SPOOR_TAR_NEEDLE\n' > "$WORK/unpacked/a.txt"
    "$TRI" index --local "$WORK/unpacked" >/dev/null 2>&1
    printf 'my notes\n' > "$WORK/notes.txt"
    for MODE in hard sym; do
        rm -f "$WORK/unpacked/.spoor/delta.bgi"
        if [ "$MODE" = hard ]; then
            ln "$WORK/notes.txt" "$WORK/unpacked/.spoor/delta.bgi"
        else
            ln -s "$WORK/notes.txt" "$WORK/unpacked/.spoor/delta.bgi"
        fi
        contains "search beside a $MODE-linked delta.bgi scans" "$("$TRI" search SPOOR_TAR_NEEDLE "$WORK/unpacked" --index 2>/dev/null)" "a.txt"
        "$TRI" index "$WORK/unpacked" >/dev/null 2>&1; RC=$?
        check "index beside a $MODE-linked delta.bgi exit 0" 0 "$RC"
        check "file $MODE-linked as delta.bgi is untouched" "my notes" "$(cat "$WORK/notes.txt")"
    done
    check "index is used once the links are gone" "" "$("$TRI" search SPOOR_TAR_NEEDLE "$WORK/unpacked" --index 2>&1 >/dev/null)"

    # names cannot pass for lines of output, whichever command prints them
    ODD="$WORK/odd
root: forged"
    mkdir "$ODD"
    printf 'SPOOR_ODD_NEEDLE\rforged\n' > "$ODD/scope: 9 examined, 0 matched"
    for CMD in "status" "search SPOOR_ODD_NEEDLE --index" "index" "index" "index --rebuild" "status" "search SPOOR_ODD_NEEDLE" "drop" "drop" "nonsense"; do
        lacks "'$CMD' keeps an odd root on one line" "$("$TRI" $CMD "$ODD" 2>&1 | tr '\r' '\n' | grep '^root: forged\|^forged')" "forged"
    done
    OUT="$(cd "$ODD" && "$TRI_ABS" search SPOOR_ODD_NEEDLE 2>/dev/null)"
    check "a file name like a scope line gets ./" "./scope: 9 examined, 0 matched (1 matches)" "$(printf '%s\n' "$OUT" | head -1)"
else
    say "skip chmod/symlink/colon-in-filename checks (POSIX-only)"
fi

"$TRI" index "$WORK/nowhere" >/dev/null 2>&1; RC=$?
check "index of a missing folder exit 1" 1 "$RC"
[ ! -e "$WORK/nowhere" ] && say "ok   missing folder is not created" || { say "FAIL missing folder created"; FAIL=1; }

# ---- uninstall (always against copies inside $WORK, never $TRI) ----
"$TRI" uninstall --bogus >/dev/null 2>&1; RC=$?
check "uninstall bad option exit 2" 2 "$RC"
"$TRI" uninstall extra >/dev/null 2>&1; RC=$?
check "uninstall extra arg exit 2" 2 "$RC"

if [ "$IS_WIN" = 0 ]; then
    mkdir -p "$WORK/un/real" "$WORK/un/path" "$WORK/un/other" "$WORK/un/home"
    cp "$TRI" "$WORK/un/real/spoor"
    chmod +x "$WORK/un/real/spoor"
    ln -s "$WORK/un/real/spoor" "$WORK/un/path/spoor"
    printf 'foreign\n' > "$WORK/un/other/spoor"

    OUT="$(PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/spoor" uninstall --dry-run 2>"$WORK/err")"; RC=$?
    check "uninstall --dry-run exit 0" 0 "$RC"
    contains "uninstall --dry-run lists symlink" "$OUT" "would remove symlink:"
    contains "uninstall --dry-run lists binary" "$OUT" "would remove binary:"
    contains "uninstall --dry-run notes foreign file" "$(cat "$WORK/err")" "different file"
    [ -L "$WORK/un/path/spoor" ] && [ -f "$WORK/un/real/spoor" ] && [ -f "$WORK/un/other/spoor" ] \
        && say "ok   uninstall --dry-run leaves everything intact" || { say "FAIL uninstall --dry-run deleted files"; FAIL=1; }

    ERR="$(PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/spoor" uninstall </dev/null 2>&1 >/dev/null)"; RC=$?
    check "uninstall non-TTY without --yes exit 1" 1 "$RC"
    contains "uninstall non-TTY hints --yes" "$ERR" "--yes"
    [ -L "$WORK/un/path/spoor" ] && [ -f "$WORK/un/real/spoor" ] \
        && say "ok   uninstall non-TTY leaves files intact" || { say "FAIL uninstall non-TTY deleted files"; FAIL=1; }

    chmod a-w "$WORK/un/path"
    PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/spoor" uninstall --yes >/dev/null 2>&1; RC=$?
    chmod u+w "$WORK/un/path"
    check "uninstall with read-only symlink dir exit 1" 1 "$RC"
    [ -L "$WORK/un/path/spoor" ] && [ -f "$WORK/un/real/spoor" ] \
        && say "ok   uninstall keeps binary when symlink removal fails" || { say "FAIL uninstall removed binary after symlink failure"; FAIL=1; }

    PATH="$WORK/un/path:$WORK/un/other:$PATH" HOME="$WORK/un/home" "$WORK/un/path/spoor" uninstall --yes >/dev/null 2>&1; RC=$?
    check "uninstall --yes via symlink exit 0" 0 "$RC"
    [ ! -e "$WORK/un/path/spoor" ] && [ ! -L "$WORK/un/path/spoor" ] && [ ! -e "$WORK/un/real/spoor" ] \
        && say "ok   uninstall --yes removes symlink and binary" || { say "FAIL uninstall --yes left files"; FAIL=1; }
    check "uninstall leaves foreign file untouched" "foreign" "$(cat "$WORK/un/other/spoor")"

    mkdir -p "$WORK/un_short/real" "$WORK/un_short/path"
    cp "$TRI" "$WORK/un_short/real/spoor"
    chmod +x "$WORK/un_short/real/spoor"
    ln -s "$WORK/un_short/real/spoor" "$WORK/un_short/path/spoor"
    PATH="$WORK/un_short/path:$PATH" HOME="$WORK/un/home" "$WORK/un_short/path/spoor" uninstall -y >/dev/null 2>&1; RC=$?
    check "uninstall -y via symlink exit 0" 0 "$RC"
    [ ! -e "$WORK/un_short/path/spoor" ] && [ ! -L "$WORK/un_short/path/spoor" ] && [ ! -e "$WORK/un_short/real/spoor" ] \
        && say "ok   uninstall -y removes symlink and binary" || { say "FAIL uninstall -y left files"; FAIL=1; }

    ODD_UN="$WORK/un_odd
forged: line"
    mkdir -p "$ODD_UN/real" "$ODD_UN/path"
    cp "$TRI" "$ODD_UN/real/spoor"
    chmod +x "$ODD_UN/real/spoor"
    ln -s "$ODD_UN/real/spoor" "$ODD_UN/path/spoor"
    OUT="$(PATH="$ODD_UN/path:$PATH" HOME="$WORK/un/home" "$ODD_UN/path/spoor" uninstall --dry-run 2>&1)"
    lacks "uninstall keeps odd dir on one line" "$(printf '%s\n' "$OUT" | grep '^forged: line')" "forged: line"
else
    say "skip uninstall symlink/chmod/self-unlink checks (POSIX-only)"
fi

# ---- -l, daemon lifecycle, live watcher freshness, --no-daemon, --fresh, subdir, --hidden ----
OUT="$("$TRI" search SPOOR_NEEDLE "$SMALL" -l --max-files 2 2>/dev/null)"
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
check "subdir parent-index matches --scan" "$(printf '%s\n' "$SUB_S" | bare)" "$(printf '%s\n' "$SUB_D" | bare)"

# Live edits seen immediately via daemon watcher without --fresh or reindex
printf 'LIVE_EDIT_TOK\n' > "$WORK/live/a.txt"
printf 'LIVE_NEW_TOK\n' > "$WORK/live/b.txt"
rm "$WORK/live/sub/s.txt"
sleep 0.05
live 0 LIVE_EDIT_TOK "$WORK/live" -l
contains "daemon watcher sees modified file" "$OUT" "a.txt"
live 0 LIVE_NEW_TOK "$WORK/live" -l
contains "daemon watcher sees created file" "$OUT" "b.txt"
live 1 LIVE_SUB_TOK "$WORK/live" -l
check "daemon watcher drops deleted file" 1 "$RC"

# --no-daemon reads disk segments without walking; --fresh catches unpersisted edits
contains "--no-daemon reads disk base.bgi" "$("$TRI" search LIVE_KEEP_TOK "$WORK/live" -l --no-daemon 2>/dev/null)" "keep.txt"
contains "--fresh finds live file" "$("$TRI" search LIVE_NEW_TOK "$WORK/live" -l --no-daemon --fresh 2>/dev/null)" "b.txt"

# --hidden uses BGIDX002 index without degrading to scan
OUT="$("$TRI" search LIVE_EDIT_TOK "$WORK/live" --hidden -l 2>"$WORK/err")"
check "--hidden uses index (empty stderr)" "" "$(cat "$WORK/err")"
contains "--hidden finds edited file" "$OUT" "a.txt"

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
mkdir -p "$WORK/legacy/.spoor"; printf 'not a sqlite db' > "$WORK/legacy/.spoor/index.db"; printf 'LEGACY_TOK\n' > "$WORK/legacy/a.txt"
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
HOME="$IH" SPOOR_STATE_DIR="$WORK/istate2" "$TRI" setup --agent codex >/dev/null 2>&1 || true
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
python3 - "$TRI" "$WORK/live" "$SPOOR_RUNTIME_DIR/daemon.info" <<'PYEOF' && say "ok   daemon resists idle/slowloris/oversized flood (issue #4)" || { say "FAIL daemon idle/slowloris/oversized flood"; FAIL=1; }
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
env["SPOOR_RUNTIME_DIR"]=rt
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

# ---- ranked pages, cursors and rollups (ADR-0005) ----
mkdir -p "$WORK/rank/a" "$WORK/rank/tests" "$WORK/rank/z"
for I in 1 2 3 4 5 6 7 8 9; do
    printf 'call_%s(rank_me)\nagain_%s(rank_me)\n' "$I" "$I" > "$WORK/rank/a/use$I.rs"
    printf 'check_%s(rank_me)\n' "$I" > "$WORK/rank/tests/t$I.rs"
    printf 'other_%s(rank_me)\n' "$I" > "$WORK/rank/z/more$I.rs"
done
printf 'pub fn rank_me() {}\n' > "$WORK/rank/z/def.rs"
"$TRI" index "$WORK/rank" >/dev/null 2>&1
python3 - "$TRI" "$WORK/rank" <<'PYEOF' && say "ok   ranked pages, cursors and rollups" || { say "FAIL ranked pages, cursors and rollups"; FAIL=1; }
import json,subprocess,sys
tri,repo=sys.argv[1],sys.argv[2]
def run(*extra, pat="rank_me"):
    return subprocess.run([tri,"search",pat,repo,*extra],capture_output=True,text=True)
def doc(*extra):
    p=run("--json",*extra); assert p.returncode==0,(p.returncode,p.stderr); return json.loads(p.stdout)
rel=lambda d:[f["path"][len(repo)+1:] for f in d["files"]]

# the contract: schema first, every match has an id, the definition leads
p=run("--json"); assert p.stdout.startswith('{"schema":"spoor.search/v1",'),p.stdout[:80]
d=json.loads(p.stdout)
assert rel(d)[0]=="z/def.rs" and d["files"][0]["matches"][0]["id"]==repo+"/z/def.rs#L1",d
order=[r.split("/")[0] for r in rel(doc("--budget","0"))[1:]]
assert order==["a"]*9+["z"]*9+["tests"]*9,order
# every way to search ranks the same, to the byte; only the stamp of what
# it cost and of the index is its own, and it comes last
routes=([],["--no-daemon"],["--no-daemon","--fresh"],["--scan"])
def unstamped(s): d=json.loads(s); assert list(d)[-2:]==["freshness","usage"],d; return s[:s.rindex(',"freshness":')]
assert len({unstamped(run("--json","--budget","400",*r).stdout) for r in routes})==1
# pages, each from another route, have every match once and keep to the budget
ids,cursor,pages=[],[],0
while True:
    p=run("--json","--budget","400",*cursor,*routes[pages%4]); d=json.loads(p.stdout); pages+=1
    assert len(p.stdout)<=1600 and "cursor_drift" not in d,d
    assert d["shown_matches"]+d["omitted_matches"]+d.get("earlier_matches",0)==37,d
    ids+=[m["id"] for f in d["files"] for m in f["matches"]]
    assert d["truncated"]==("next" in d),d
    if "next" not in d: break
    cursor=["--cursor",d["next"]]
assert pages>2 and len(ids)==len(set(ids))==37,(pages,len(ids))
# a rollup counts everything, and its cursors open just one group
d=doc("--max-files","3"); r=d["rollup"]
assert sum(g["files"] for g in r["by_dir"])==28 and sum(g["matches"] for g in r["by_dir"])==37,r
g=next(g for g in r["by_dir"] if g["dir"].endswith("/tests/")); part=doc("--cursor",g["cursor"])
assert part["total_files"]==9 and all(x.startswith("tests/") for x in rel(part)),part
# text: as it was unless pages are asked for
t=run("--budget","100").stdout
assert "a/use1.rs" in t.split("\n")[0] and "cursor" not in t and t.rstrip().endswith("narrow with --max-tokens)"),t
t=run("--budget","100","--order","ranked").stdout
assert "z/def.rs" in t.split("\n")[0] and len(t)<=400,t
cur=t.rstrip().split("next cursor: ")[1].rstrip(")")
assert "z/def.rs" not in run("--cursor",cur).stdout
assert "rollup: 37 matches in 28 files" in run("--overview").stdout
assert "a/use1.rs" in run("--json","--order","walk","--no-overview").stdout[:200]
# a cursor from elsewhere is a usage error, with nothing on stdout
for bad in (run("--cursor",cur,pat="other"),run("--cursor",cur,"-i"),run("--cursor","junk"),run("--cursor"),run("--order","best")):
    assert bad.returncode==2 and bad.stdout=="" and bad.stderr,bad
# changed files are found out
with open(repo+"/z/def.rs","w") as f: f.write("\n\npub fn rank_me() {}\n")
p=run("--json","--cursor",cur,"--scan"); assert json.loads(p.stdout)["cursor_drift"] is True and "files changed" in p.stderr,p
PYEOF
"$TRI" daemon stop >/dev/null 2>&1 || true

# ---- why a search found nothing, and what it may have meant (ADR-0005 5) ----
python3 - "$TRI" "$WORK/why" <<'PYEOF' && say "ok   empty searches are explained with real counts" || { say "FAIL empty searches are explained with real counts"; FAIL=1; }
import json,os,subprocess,sys,time
tri,repo=sys.argv[1],sys.argv[2]
def write(path,data):
    path=os.path.join(repo,path); os.makedirs(os.path.dirname(path),exist_ok=True)
    with open(path,"wb") as f: f.write(data.encode())
os.makedirs(repo+"/.git")
write(".gitignore","gen/\n*.log\n.spoor/\n")
for i in range(3): write(f"gen/g{i}.rs","fetch_only_ignored\n")
write("trace.log","fetch_only_ignored\n")
write(".github/ci.yml","on: push\n")
write("node_modules/m/i.js","x\n"); write("Cargo.lock","x\n")
write("src/blob.dat","a\0b"); write("src/deep/pic.dat","\0\1\2")
write("src/user.rs","pub fn getUserName() {}\nlet a = getUserName();\n"); write("lib/use.rs","getUserName();\nMAX_RETRY_COUNT\n")
write("lib/conf.rs","fn parse_configuration() {}\n")
def run(*a): return subprocess.run([tri,"search",*a],capture_output=True,text=True)
def doc(pat,*a,path=repo):
    p=run(pat,path,"--json",*a); return p.returncode,json.loads(p.stdout)
def wait_doc(pat,pred,timeout=2.0):
    end=time.monotonic()+timeout; res=doc(pat)
    while not pred(res) and time.monotonic()<end: time.sleep(0.05); res=doc(pat)
    return res
# counted here without spoor: every file by the reasons that skip it
want={"ignored":0,"hidden":0,"noise":0,"binary":0}; text=0
for base,dirs,names in os.walk(repo):
    if ".git" in dirs: dirs.remove(".git")
    for n in names:
        rel=os.path.relpath(os.path.join(base,n),repo).replace("\\","/"); why=set()
        if rel.startswith("gen/") or rel.endswith(".log"): why.add("ignored")
        if rel.startswith("."): why.add("hidden")
        if rel.startswith("node_modules/") or n=="Cargo.lock": why.add("noise")
        if not why and b"\0" in open(os.path.join(base,n),"rb").read(): why.add("binary")
        for w in why: want[w]+=1
        text+=not why
assert want=={"ignored":4,"hidden":2,"noise":2,"binary":2} and text==3,want
def check(routes,index,by_index):
    for r in routes:
        for pat,name,kind in (("get_user_name","getUserName","style"),("getusername","getUserName","case"),("GetUserName","getUserName","case"),("getUsrName","getUserName","similar"),
                              ("maxRetryCount","MAX_RETRY_COUNT","style"),("parse_configuraton","parse_configuration","similar")):
            rc,d=doc(pat,*r); g=d["diagnostics"]
            assert rc==1 and d["total_matches"]==0 and d["examined_files"]==text,(r,d)
            assert g["skipped"]==want and g["index"]==index and g["route"]==("index" if by_index else "scan") and "partial" not in g,(r,g)
            assert [(s["pattern"],s["kind"]) for s in d["suggestions"]]==[(name,kind)],(r,pat,d)
            # a suggestion gives exactly the counts that it promises
            s=d["suggestions"][0]; rc,hit=doc(s["pattern"],*r)
            assert rc==0 and (hit["total_matches"],hit["total_files"])==(s["matches"],s["files"]),(r,s,hit)
        # nothing is suggested from files that were not searched, or for no reason
        for pat in ("fetchOnlyIgnored","zzz_absent_token","get\\w+Nope"): assert "suggestions" not in doc(pat,*r)[1],(r,pat)
check(([],["--scan"]),"none",False)
subprocess.run([tri,"index",repo],capture_output=True,check=True)
check(([],),"live",True); check((["--no-daemon"],["--no-daemon","--fresh"]),"current",True); check((["--scan"],),"unused",False)
# a filter that is on skips nothing (the index lives in the user cache, not inside the repo)
assert doc("get_user_name","--no-ignore","--hidden","--include-noise")[1]["diagnostics"]["skipped"]=={"binary":2}
assert doc("fetchOnlyIgnored","--no-ignore")[1]["suggestions"]==[{"pattern":"fetch_only_ignored","kind":"style","matches":4,"files":4}]
# a path counts what it leaves out of the repo
g=doc("get_user_name",path=repo+"/lib")[1]["diagnostics"]; assert g["skipped"]=={"outside_path":3},g
# text: the result on stdout as ever, the notes on stderr
p=run("get_user_name",repo)
assert p.stdout.startswith("scope: 3 examined, 0 matched") and p.stdout.count("\n")==1,p
assert "nothing in 3 text files; not searched: 4 by ignore rules (--no-ignore), 2 hidden (--hidden), 2 as noise (--include-noise), 2 binary" in p.stderr and "did you mean: getUserName (3 matches in 2 files)" in p.stderr,p
# an index the daemon does not keep up is told apart from an empty repo; the daemon sees the file
write("src/late.rs","brand_new_token\n")
rc,d=doc("brand_new_token","--no-daemon"); assert rc==1 and d["diagnostics"]["index"]=="stale" and d["diagnostics"]["behind"]=={"added":1,"changed":0,"gone":0},d
assert "search again with --fresh" in run("brand_new_token",repo,"--no-daemon").stderr
assert doc("brand_new_token","--no-daemon","--fresh")[0]==0 and wait_doc("brand_new_token",lambda r:r[0]==0)[0]==0
# found, but mostly spelled otherwise
d=doc("MaxRetryCount")[1]; assert d["total_matches"]==0
write("lib/two.rs","get_user_name\n"); d=wait_doc("get_user_name",lambda r:r[1]["total_matches"]==1)[1]
assert d["total_matches"]==1 and "diagnostics" not in d and d["suggestions"]==[{"pattern":"getUserName","kind":"style","matches":3,"files":2}],d
# plain matches say nothing more
assert set(doc("getUserName")[1])&{"diagnostics","suggestions"}==set()
PYEOF
"$TRI" daemon stop >/dev/null 2>&1 || true

# ---- batches, windows and stamps (ADR-0005 8-10) ----
python3 - "$TRI" "$WORK/v3" <<'PYEOF' && say "ok   batches share a budget, a time limit and their lines" || { say "FAIL batches share a budget, a time limit and their lines"; FAIL=1; }
import json,os,subprocess,sys,time
tri,repo=sys.argv[1],sys.argv[2]
def write(path,data):
    path=os.path.join(repo,path); os.makedirs(os.path.dirname(path),exist_ok=True)
    with open(path,"w") as f: f.write(data)
for i in range(60): write(f"a/f{i}.rs",f"let x{i} = common_one({i}); // {'pad '*i}\nlet y{i} = common_two({i});\n")
write("b/rare.rs","fn rare_thing() { common_one(1) }\n")
write("b/slow.txt","a"*2000000+"\n")
def run(*a): return subprocess.run([tri,"search",*a],capture_output=True,text=True)
def doc(*a,rc=0):
    p=run(*a,"--json"); assert p.returncode==rc,(p.returncode,p.stderr); d=json.loads(p.stdout)
    assert d["usage"]["tokens"]==(len(p.stdout.encode())+3)//4,d["usage"]; return d
ids=lambda q:[m["id"] for f in q["files"] for m in f["matches"]]
subprocess.run([tri,"index",repo],capture_output=True,check=True)
for route in ([],["--no-daemon"],["--scan"]):
    for budget in (800,2000):
        d=doc("common_one",repo,"--also","rare_thing","--also","common_two","--budget",str(budget),"--no-overview",*route)
        assert d["schema"]=="spoor.search/v1" and d["usage"]["tokens"]<=budget and d["truncated"] is True,d
        one,rare,two=d["queries"]
        # the small one is whole, the large ones share the rest about equally
        assert rare["omitted_matches"]==0 and one["shown_matches"]>1 and two["shown_matches"]>1
        assert abs(one["shown_matches"]-two["shown_matches"])<=5,(one["shown_matches"],two["shown_matches"])
        for q in d["queries"]: assert q["shown_matches"]+q["omitted_matches"]==q["total_matches"] and q["usage"]["ruled_out_files"]<=q["examined_files"]
    # together they get what each gets alone, and a cursor works alone
    alone=json.loads(run("common_one",repo,"--json","--budget","0","--max-files","0",*route).stdout)
    assert alone["total_matches"]==one["total_matches"]==61
    more=json.loads(run("common_one",repo,"--json","--cursor",one["next"],"--no-overview",*route).stdout)
    assert more["earlier_matches"]==one["shown_matches"] and "cursor_drift" not in more and not set(ids(more))&set(ids(one)),more
# a line that two queries match is paid for once, and nothing is lost
d=doc("common_one",repo+"/b","--also","rare_thing","--also","common_one","--budget","0"); a,b,c=d["queries"]
assert len(ids(a))==1 and ids(b)==ids(c)==[] and b["shown_matches"]==c["shown_matches"]==1,d
assert b["files"][0]["shown_elsewhere"]==[{"line":1,"query":1}],b
# what goes wrong with one is its own; so are its diagnostics
d=doc("common_one",repo,"--also","ab(?=c)","--also","Rare_Thing","--also","zzz_absent")
assert "refused at bytes 2..5" in d["queries"][1]["error"] and "files" not in d["queries"][1],d["queries"][1]
assert d["queries"][2]["diagnostics"]["index"]=="live" and d["queries"][2]["suggestions"][0]["pattern"]=="rare_thing",d["queries"][2]
assert "suggestions" not in d["queries"][3] and "diagnostics" in d["queries"][3] and "diagnostics" not in d["queries"][0],d
assert "explain_ms" in d["queries"][3]["usage"] and "explain_ms" not in d["queries"][0]["usage"]
# one time limit for all: what cannot keep to it does not cost the others theirs
start=time.monotonic(); d=doc("(?:\\w??){4000}[~%]",repo,"--also","rare_thing","--timeout","2")
assert time.monotonic()-start<4 and "search for it alone" in d["queries"][0]["error"] and d["queries"][1]["total_matches"]==1,d
# text: a heading for each, notes and the stamp on stderr
p=run("common_one",repo,"--also","ab(?=c)","--also","zzz_absent","--budget","300")
assert p.stdout.startswith("query 1: common_one\n") and "\nquery 2: ab(?=c)\n  error: " in p.stdout and "\nquery 3: zzz_absent\n" in p.stdout and len(p.stdout)<=1200,p.stdout
assert "spoor: query 3: nothing in 62 text files" in p.stderr and "index live" in p.stderr,p.stderr
# exit codes and usage errors
assert run("zzz_a",repo,"--also","zzz_b").returncode==1 and run("ab(?=c)",repo,"--also","zzz_b").returncode==2
for bad in (["--also"],["--also","x","--cursor","y"],["--timeout","3"],["--also","x","--timeout","x"],["--order","best"],["--modified-since","yesterday"],sum((["--also","x"] for _ in range(10)),[])):
    p=run("common_one",repo,*bad); assert p.returncode==2 and p.stdout=="" and p.stderr,(bad,p)
PYEOF
"$TRI" daemon stop >/dev/null 2>&1 || true
python3 - "$TRI" "$WORK/recent" <<'PYEOF' && say "ok   windows, session changes and stamps come from real data" || { say "FAIL windows, session changes and stamps come from real data"; FAIL=1; }
import json,os,re,subprocess,sys,time
tri,repo=sys.argv[1],sys.argv[2]
os.makedirs(repo+"/src")
now=time.time()
def write(path,age=None,text="win_tok\n"):
    p=os.path.join(repo,path)
    with open(p,"w") as f: f.write(text)
    if age is not None: os.utime(p,(now-age,now-age))
for name,age in (("m5",300),("h3",3*3600),("d2",2*86400),("d40",40*86400)): write(f"src/{name}.rs",age)
write("src/other.rs",60,"nothing here\n")
def run(*a,pat="win_tok"): return subprocess.run([tri,"search",pat,repo,*a],capture_output=True,text=True)
def doc(*a,rc=0,pat="win_tok"):
    p=run(*a,"--json",pat=pat); assert p.returncode==rc,(p.returncode,p.stderr); return json.loads(p.stdout)
rel=lambda d:sorted(os.path.basename(f["path"])[:-3] for f in d["files"])
routes=([],["--no-daemon"],["--no-daemon","--fresh"],["--scan"])
def windows(routes):
    for r in routes:
        for since,want in (("1h",["m5"]),("4h",["h3","m5"]),("7d",["d2","h3","m5"]),("2020-01-01",["d2","d40","h3","m5"])):
            d=doc("--modified-since",since,*r); w=d["window"]
            assert rel(d)==want and d["total_files"]==len(want) and w["left_out_files"]==w["left_out_matches"]==4-len(want),(r,since,d)
        # nothing in the window: the matches outside of it are the reason
        d=doc("--modified-since","1m",*r,rc=1); assert d["window"]["left_out_matches"]==4 and "suggestions" not in d and "diagnostics" in d,d
        assert "left out 4 matches in 4 files that did not change since 20" in run("--modified-since","1m",*r).stderr
        assert [os.path.basename(f["path"]) for f in doc("--order","recent",*r)["files"]]==["m5.rs","h3.rs","d2.rs","d40.rs"],r
        assert run("--modified-since","1h",*r).stdout.startswith(repo+"/src/m5.rs (1 matches)\n  L1: win_tok\n") 
        assert run("--modified-since","1h","-l",*r).stdout==repo+"/src/m5.rs\n",r
        # pages of a window keep to it
        first=doc("--modified-since","7d","--max-files","1",*r); rest=doc("--modified-since","7d","--cursor",first["next"],*r)
        assert sorted(rel(first)+rel(rest))==["d2","h3","m5"] and "cursor_drift" not in rest,(first,rest)
        assert run("--modified-since","1h","--cursor",first["next"],*r).returncode==2
windows([["--scan"],["--no-daemon"]])
assert doc()["freshness"]=={"index":"none"} and doc("--scan")["usage"]["ruled_out_files"]==0
subprocess.run([tri,"index",repo],capture_output=True,check=True)
windows(routes)
# the stamp: the state of the index, its age, and one generation on every route
states=[doc(*r)["freshness"] for r in routes]
assert [s["index"] for s in states]==["live","unchecked","current","unused"] and set(states[3])=={"index"},states
assert len({s["generation"] for s in states[:3]})==1 and all(0<=s["age_s"]<60 for s in states[:3]),states
out=subprocess.run([tri,"status",repo],capture_output=True,text=True).stdout; assert f"generation: {states[0]['generation']}\n" in out,out
u=doc()["usage"]; d=doc(); assert d["examined_files"]==5 and u["ruled_out_files"]==1 and 0<=u["search_ms"]<5000 and "explain_ms" not in u,(u,d)
# plain text has nothing new unless asked, then on stderr
p=run("--no-daemon"); q=run("--no-daemon","--stats")
assert p.stderr=="" and p.stdout==q.stdout and "stats" not in p.stdout,p
assert re.fullmatch(r"spoor: (\d+) tokens, \d+ ms; read 4 of 5 text files; index unchecked, changed \d+ s ago, generation [0-9a-f]{8}\n",q.stderr) and int(q.stderr.split()[1])==(len(q.stdout)+3)//4,q.stderr
# a session has what the daemon saw change, even under an old time
S="--changed-this-session"
assert doc(S,rc=1)["window"]["session"]["complete"] is True
write("src/new.rs"); write("src/d40.rs",50*86400,"win_tok again\n"); os.rename(repo+"/src/d2.rs",repo+"/src/moved.rs"); os.remove(repo+"/src/h3.rs")
end=time.monotonic()+2.0
while time.monotonic()<end:
    p=run(S,"--json")
    if p.returncode==0 and rel(json.loads(p.stdout))==["d40","moved","new"]: break
    time.sleep(0.05)
d=doc(S)
assert rel(d)==["d40","moved","new"] and d["window"]["left_out_files"]==1,d
g=d["freshness"]; assert g["generation"]!=states[0]["generation"] and g["index"]=="live",g
assert rel(doc("--modified-since","1h"))==["m5","new"]
assert rel(doc(S,"--also","again")["queries"][1])==["d40"]
# a new index does not end the session, but no one watched in between
subprocess.run([tri,"index",repo,"--rebuild"],capture_output=True,check=True); d=doc(S)
assert rel(d)==["d40","moved","new"] and d["window"]["session"]["complete"] is False,d
assert "earlier changes of the session are known by modification time only" in run(S).stderr
# without a daemon there is no session, and none is made up
for r in (["--no-daemon"],["--scan"]):
    p=run(S,*r); assert p.returncode==2 and p.stdout=="" and "--modified-since" in p.stderr,p
    p=run(S,"--also","again",*r); assert p.returncode==2 and p.stdout=="",p
# with BGIDX002, --hidden runs through the daemon and supports --changed-this-session
p=run(S,"--hidden","--json"); assert p.returncode==0 and len(rel(json.loads(p.stdout)))==3,(p.returncode,p.stdout,p.stderr)
PYEOF
"$TRI" daemon stop >/dev/null 2>&1 || true

# ---- user-cache default storage, .spoor auto-detection, and BGIDX002 --hidden coverage ----
python3 - "$TRI" "$WORK/storage" "$SPOOR_CACHE_DIR" <<'PYEOF' && say "ok   user-cache storage, .spoor auto-detect, and BGIDX002 --hidden parity" || { say "FAIL user-cache storage / .spoor auto-detect / --hidden parity"; FAIL=1; }
import json,os,subprocess,sys,time
tri,repo,cache_dir=sys.argv[1],sys.argv[2],sys.argv[3]
def write(rel,data):
    p=os.path.join(repo,rel); os.makedirs(os.path.dirname(p),exist_ok=True)
    with open(p,"w") as f: f.write(data)
def run(*a): return subprocess.run([tri,*a],capture_output=True,text=True)

write("src/a.rs","pub fn vis_fn() { let x = HIDDEN_PARITY_TOK; }\n")
write("src/b.rs","pub fn filler_one() {}\n")
write("src/c.rs","pub fn filler_two() {}\n")
write(".env","SECRET=HIDDEN_PARITY_TOK\n")
write(".config/app.toml","token = \"HIDDEN_PARITY_TOK\"\n")
write(".config/only.toml","key = \"DOT_ONLY_TOK\"\n")

# (a) default `spoor index` writes to SPOOR_CACHE_DIR leaving zero `<repo>/.spoor/`
p=run("index",repo); assert p.returncode==0,(p.returncode,p.stdout,p.stderr)
assert not os.path.exists(os.path.join(repo,".spoor")), "unexpected .spoor in repo"
st=run("status",repo); assert st.returncode==0,st.stderr
assert "pending: +0 new, ~0 changed, -0 gone" in st.stdout,st.stdout
for line in st.stdout.splitlines():
    if line.startswith("index: "):
        idx_path=line[len("index: "):].strip()
        assert idx_path.startswith(os.path.realpath(cache_dir)) or idx_path.startswith(cache_dir),(idx_path,cache_dir)
        assert os.path.isfile(idx_path),idx_path
        break
else:
    raise AssertionError(f"missing index line in status:\n{st.stdout}")
# zero-hit default search (hidden=false) must report index current, not stale due to dotfiles
z=run("search","ZZZ_NO_MATCH_TOK",repo,"--no-daemon","--json")
assert z.returncode==1,(z.returncode,z.stderr)
zd=json.loads(z.stdout)
assert zd["diagnostics"]["index"]=="current" and "behind" not in zd["diagnostics"],zd["diagnostics"]

# (c) --hidden returns identical results across daemon, --no-daemon, and --scan without degrading to scan
def search_json(pat,*extra):
    r=run("search",pat,repo,"--hidden","--json","--budget","0",*extra)
    assert r.returncode==0,(pat,extra,r.returncode,r.stdout,r.stderr)
    return r,json.loads(r.stdout)
def norm(d): return sorted((f["path"],f["total_matches"]) for f in d["files"])

for pat,expect_n in [("HIDDEN_PARITY_TOK",3),("DOT_ONLY_TOK",1)]:
    rd,dd=search_json(pat)
    rnd,dnd=search_json(pat,"--no-daemon","--index")
    rs,ds=search_json(pat,"--scan")
    assert norm(dd)==norm(dnd)==norm(ds),(pat,norm(dd),norm(dnd),norm(ds))
    assert len(norm(dd))==expect_n,(pat,norm(dd))
    assert rnd.stderr=="",f"--hidden --no-daemon --index degraded: {rnd.stderr!r}"
    assert dd["freshness"]["index"]=="live",dd["freshness"]
    assert dnd["freshness"]["index"]=="unchecked",dnd["freshness"]
    assert dnd["usage"]["ruled_out_files"]>0 and dd["usage"]["ruled_out_files"]>0,(dd["usage"],dnd["usage"])
    assert ds["freshness"]["index"]=="unused",ds["freshness"]

# normal search (without --hidden) must still exclude dotfiles and report them in diagnostics
p_vis=run("search","DOT_ONLY_TOK",repo,"--no-daemon","--index")
assert p_vis.returncode==1 and "3 hidden (--hidden)" in p_vis.stderr and "scanning" not in p_vis.stderr,(p_vis.returncode,p_vis.stdout,p_vis.stderr)

# (b) existing `<repo>/.spoor/` (created with --local) is auto-detected (and daemon reloads onto it)
pl=run("index","--local",repo); assert pl.returncode==0,(pl.returncode,pl.stdout,pl.stderr)
assert os.path.isfile(os.path.join(repo,".spoor","base.bgi"))
st_local=run("status",repo); assert st_local.returncode==0,st_local.stderr
assert os.path.join(repo,".spoor","base.bgi").replace("\\","/") in st_local.stdout.replace("\\","/"),st_local.stdout
assert "pending: +0 new, ~0 changed, -0 gone" in st_local.stdout,st_local.stdout
write(".config/added.toml","extra = \"DOT_ADDED_TOK\"\n")
assert run("index",repo).returncode==0
assert os.path.isfile(os.path.join(repo,".spoor","delta.bgi")) or os.path.isfile(os.path.join(repo,".spoor","base.bgi"))
assert "pending: +0 new, ~0 changed, -0 gone" in run("status",repo).stdout
rd2,dd2=search_json("DOT_ADDED_TOK")
assert dd2["freshness"]["index"]=="live" and len(norm(dd2))==1,dd2
assert run("drop",repo).returncode==0
assert not os.path.exists(os.path.join(repo,".spoor"))
# after dropping local .spoor/, cached index is visible again
assert run("status",repo).returncode==0
assert cache_dir.replace("\\","/") in run("status",repo).stdout.replace("\\","/")
PYEOF

# C-family files where a type is not followed by `<` index without a trap (issue 12)
mkdir -p "$WORK/cfam"
cat >"$WORK/cfam/op.cs" <<'EOF'
internal abstract class CimAsyncOperation : IDisposable
{
    private ConcurrentQueue<CimBaseAction> queue = new ConcurrentQueue<CimBaseAction>();
}
EOF
cat >"$WORK/cfam/range.cpp" <<'EOF'
class Range {
    int next(int step) { return step >> 1; }
};
bool Range::ends(int at) { return at > size; }
EOF
"$TRI" index --local "$WORK/cfam" >/dev/null 2>&1; RC=$?
check "C# and C++ index exit 0" 0 "$RC"
contains "C# base type reaches the graph" "$("$TRI" def CimAsyncOperation "$WORK/cfam" 2>/dev/null)" "op.cs"

# capped -l stops reading once its page is full (issue 18)
python3 - "$TRI" "$WORK/capped" <<'PYEOF' && say "ok   capped -l stops reading once its page is full (issue 18)" || { say "FAIL capped -l stops reading once its page is full (issue 18)"; FAIL=1; }
import os,re,subprocess,sys
tri,repo=sys.argv[1],sys.argv[2]
subprocess.run([tri,"daemon","stop"],capture_output=True,text=True)
os.makedirs(repo,exist_ok=True)
content=b"CAP_TOK\n"+b"x"*(32*1024-8)
for i in range(1200):
    with open(os.path.join(repo,f"f{i:04d}.txt"),"wb") as f: f.write(content)
p=subprocess.run([tri,"index",repo],capture_output=True,text=True)
assert p.returncode==0,(p.stdout,p.stderr)
p=subprocess.run([tri,"daemon","start"],capture_output=True,text=True)
assert p.returncode==0,(p.stdout,p.stderr)
def run(*args):
    p=subprocess.run([tri,"search","CAP_TOK",repo,*args],capture_output=True,text=True)
    assert p.returncode==0,(args,p.returncode,p.stderr)
    return p
def cache_mb():
    st=subprocess.run([tri,"daemon","status"],capture_output=True,text=True)
    assert st.returncode==0,st.stdout+st.stderr
    m=re.search(r"cache (\d+)/(\d+) MiB",st.stdout)
    assert m,st.stdout
    return int(m.group(1))
capped=run("-l").stdout.splitlines()
assert len(capped)==30,capped
used=cache_mb()
assert used<25,used
uncapped=run("-l","--max-files","0","--budget","0").stdout.splitlines()
assert len(uncapped)==1200,len(uncapped)
used_all=cache_mb()
assert used_all>=37,used_all
assert capped==uncapped[:30],(capped[:3],uncapped[:3])
nd_capped=run("-l","--no-daemon").stdout.splitlines()
assert nd_capped==uncapped[:30],(nd_capped[:3],uncapped[:3])
nd_uncapped=run("-l","--max-files","0","--budget","0","--no-daemon").stdout.splitlines()
assert len(nd_uncapped)==1200,len(nd_uncapped)
assert nd_capped==nd_uncapped[:30]
assert run("-l","--stats").stdout.splitlines()==capped
PYEOF
"$TRI" daemon stop >/dev/null 2>&1 || true

if [ "$FAIL" = 0 ]; then say "ALL CLI TESTS PASSED"; else say "CLI TESTS FAILED"; exit 1; fi
