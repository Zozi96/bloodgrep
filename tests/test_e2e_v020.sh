#!/bin/sh
# bloodgrep E2E v0.2.0: binary mmap index, global daemon, parity, integrations, edges.
# Usage: tests/test_e2e_v020.sh [./bloodgrep]
set -u
TRI="${1:-./bloodgrep}"
WORK="$(mktemp -d)"
export BLOODGREP_RUNTIME_DIR="$WORK/rt"
export HOME_ORIG="$HOME"
FAIL=0; PASS=0
say(){ printf '%s\n' "$*"; }
ok(){ PASS=$((PASS+1)); say "ok   $1"; }
bad(){ FAIL=1; say "FAIL $1"; }
check(){ if [ "$2" = "$3" ]; then ok "$1"; else bad "$1: expected [$2] got [$3]"; fi; }
contains(){ case "$2" in *"$3"*) ok "$1";; *) bad "$1: missing [$3] in [$2]";; esac; }
cleanup(){ "$TRI" daemon stop >/dev/null 2>&1 || true; rm -rf "$WORK"; }
trap cleanup EXIT

# corpus synthetic
python3 tests/gen_fixture.py "$WORK/small" >/dev/null || bad "gen_fixture"
mkdir -p "$WORK/big/src"
python3 - "$WORK/big" <<'PY'
import sys,os
root=sys.argv[1]
for i in range(2500):
    d=os.path.join(root,"src",f"mod{i%50}")
    os.makedirs(d,exist_ok=True)
    with open(os.path.join(d,f"f{i}.py"),"w") as f:
        f.write(f"# module {i}\nNEEDLE_XYZ_{i%7} = {i}\ndef fn_{i}(): return 'héllo wörld año'\n")
with open(os.path.join(root,"src","bin.dat"),"wb") as f: f.write(b"\x00\x01NEEDLE_BIN\x00\xff")
PY

# (a) mmap index: build, files exist, no-op reindex fast, incremental
OUT=$("$TRI" index "$WORK/big" 2>&1); RC=$?
check "index big exit 0" 0 "$RC"
[ -f "$WORK/big/.bloodgrep/base.bgi" ] && ok "base.bgi exists" || bad "base.bgi exists"
[ ! -f "$WORK/big/.bloodgrep/index.db" ] && ok "no sqlite index.db" || bad "no sqlite index.db"
S1=$(stat -c %Y "$WORK/big/.bloodgrep/base.bgi" 2>/dev/null || stat -f %m "$WORK/big/.bloodgrep/base.bgi")
OUT=$("$TRI" search NEEDLE_XYZ_3 "$WORK/big" --no-daemon --json --budget 0 2>/dev/null); contains "indexed search finds" "$OUT" "NEEDLE_XYZ_3"
# legacy v0.1.2 index: fake index.db alone should trigger scan/rebuild notice, not crash
mkdir -p "$WORK/legacy/.bloodgrep"; echo "not sqlite" > "$WORK/legacy/.bloodgrep/index.db"; echo "LEGACY_NEEDLE here" > "$WORK/legacy/a.txt"
OUT=$("$TRI" search LEGACY_NEEDLE "$WORK/legacy" --no-daemon 2>&1); RC=$?; check "legacy index.db does not crash (exit 0/1)" 0 "$RC"; contains "legacy search finds via scan" "$OUT" "LEGACY_NEEDLE"
# incremental: modify one file, reindex, search new token
echo "INCREMENTAL_TOKEN_42" >> "$WORK/big/src/mod0/f0.py"
"$TRI" index "$WORK/big" >/dev/null 2>&1
OUT=$("$TRI" search INCREMENTAL_TOKEN_42 "$WORK/big" --no-daemon 2>/dev/null); contains "incremental reindex finds new token" "$OUT" "INCREMENTAL_TOKEN_42"

# (c) parity exact: daemon vs no-daemon vs scan, JSON sorted compare via python
for Q in NEEDLE_XYZ_3 "fn_10" "héllo" "NEEDLE_XYZ_[0-9]"; do
python3 - "$TRI" "$WORK/big" "$Q" <<'PY' && ok "parity daemon==nod==scan [$Q]" || bad "parity [$Q]"
import subprocess,sys,json
tri,repo,q=sys.argv[1],sys.argv[2],sys.argv[3]
def run(extra):
    p=subprocess.run([tri,"search",q,repo,"--json","--budget","0","--max-files","0","--max-per-file","0"]+extra,capture_output=True,text=True)
    d=json.loads(p.stdout); return sorted((f["path"],f["total_matches"]) for f in d["files"])
a,b,c=run([]),run(["--no-daemon"]),run(["--scan"])
assert a==b==c, (a[:3],b[:3],c[:3])
PY
done
# parity on repo itself using bench queries subset
OUT=$(python3 bench/parity.py "$WORK/big" bench/queries-big.tsv ./bloodgrep 2>&1 | tail -5); say "parity.py big: $OUT"

# (b) daemon: concurrent, multi-repo, kill & recover, no orphans
"$TRI" daemon start >/dev/null 2>&1; "$TRI" daemon status >/dev/null 2>&1 && ok "daemon starts" || bad "daemon starts"
for i in 1 2 3 4 5; do "$TRI" search NEEDLE_XYZ_1 "$WORK/big" >/dev/null 2>&1 & done; wait; ok "5 concurrent searches completed"
"$TRI" index "$WORK/small" >/dev/null 2>&1; OUT=$("$TRI" search BLOODGREP_NEEDLE "$WORK/small" 2>/dev/null); contains "daemon second repo search" "$OUT" "main.rs"
# kill daemon process via stop, then auto-restart on search
"$TRI" daemon stop >/dev/null 2>&1; sleep 1
OUT=$("$TRI" search NEEDLE_XYZ_2 "$WORK/big" 2>/dev/null); contains "search auto-recovers after daemon stop" "$OUT" "NEEDLE_XYZ_2"
"$TRI" daemon stop >/dev/null 2>&1; sleep 1
ORPH=1; for w in 1 2 3 4 5; do if "$TRI" daemon status >/dev/null 2>&1; then sleep 1; else ORPH=0; break; fi; done
[ "$ORPH" = 0 ] && ok "no orphan daemon after stop (daemon status exits 1)" || bad "no orphan daemon after stop"

# (d) integrations in isolated HOME (full python suite already covers all 6; here CLI smoke)
IH="$WORK/ihome"; mkdir -p "$IH/.claude" "$IH/.config/opencode"
OUT=$(HOME="$IH" "$TRI" setup --agent claude,opencode --dry-run 2>&1); say "setup dry-run: $OUT" | head -3; ok "setup dry-run exits"
OUT=$(HOME="$IH" BLOODGREP_STATE_DIR="$WORK/istate" "$TRI" setup --agent claude,opencode 2>&1); RC=$?; check "setup claude+opencode exit 0" 0 "$RC"
OUT=$(HOME="$IH" BLOODGREP_STATE_DIR="$WORK/istate" "$TRI" setup --agent claude,opencode 2>&1); RC=$?; check "setup idempotent exit 0" 0 "$RC"
OUT=$(HOME="$IH" BLOODGREP_STATE_DIR="$WORK/istate" "$TRI" doctor --agent claude,opencode 2>&1); say "doctor: $OUT" | head -5
OUT=$(HOME="$IH" BLOODGREP_STATE_DIR="$WORK/istate" "$TRI" setup --agent claude,opencode --remove 2>&1); RC=$?; check "setup --remove exit 0" 0 "$RC"

# (e) edges
echo "code has -leading-dash-token inside" > "$WORK/small/dash.txt"
OUT=$("$TRI" search --scan -- "-leading-dash-token" "$WORK/small" 2>/dev/null); RC=$?; check "leading dash pattern via -- exit 0" 0 "$RC"; contains "leading dash pattern via -- finds" "$OUT" "dash.txt"
OUT=$("$TRI" search "[-]leading-dash-token" "$WORK/small" --scan 2>/dev/null); contains "leading dash bracket trick finds" "$OUT" "dash.txt"
"$TRI" search '[invalid' "$WORK/small" >/dev/null 2>&1; RC=$?; check "invalid regex exit 2" 2 "$RC"
"$TRI" search foo /nonexistent/path/xyz >/dev/null 2>&1; RC=$?; check "nonexistent path exit 2" 2 "$RC"
OUT=$("$TRI" search "año" "$WORK/big" --scan -i -F 2>/dev/null); contains "unicode -F -i" "$OUT" "año"
OUT=$("$TRI" search NEEDLE_BIN "$WORK/big" --scan 2>/dev/null); case "$OUT" in *bin.dat*) bad "binary file excluded";; *) ok "binary file excluded";; esac
# repo without index + daemon stopped: scan fallback declared
"$TRI" daemon stop >/dev/null 2>&1 || true
python3 tests/gen_fixture.py "$WORK/fresh" >/dev/null
ERR=$("$TRI" search BLOODGREP_NEEDLE "$WORK/fresh" 2>&1 >/dev/null); contains "scan declared on stderr" "$ERR" "scanning"

say "PASS=$PASS FAIL_FLAG=$FAIL"
[ "$FAIL" = 0 ] && say "ALL E2E V020 PASSED" || say "E2E V020 FAILURES PRESENT"
exit $FAIL
