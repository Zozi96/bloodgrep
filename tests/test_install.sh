#!/bin/sh
# Offline tests for install.sh. Usage: sh tests/test_install.sh [./bloodgrep]
set -eu

BIN="${1:-./bloodgrep}"
INSTALLER="./install.sh"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
FAIL=0
mkdir -p "$WORK/home" "$WORK/state"
export HOME="$WORK/home"
export BLOODGREP_STATE_DIR="$WORK/state"
export BLOODGREP_RUNTIME_DIR="$WORK/rt"

say() { printf '%s\n' "$*"; }
pass() { say "ok   $1"; }
fail() { say "FAIL $1"; FAIL=1; }

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum < "$1" | awk '{print $1}'
  else
    shasum -a 256 < "$1" | awk '{print $1}'
  fi
}

[ -x "$BIN" ] || { say "FAIL binary not executable: $BIN"; exit 1; }
[ -f "$INSTALLER" ] || { say "FAIL installer missing: $INSTALLER"; exit 1; }

# Prepare a valid archive containing only ./bloodgrep.
mkdir -p "$WORK/stage"
cp "$BIN" "$WORK/stage/bloodgrep"
chmod 0755 "$WORK/stage/bloodgrep"
GOOD_ARCHIVE="$WORK/bloodgrep-0.1.2-test.tar.gz"
COPYFILE_DISABLE=1 tar -czf "$GOOD_ARCHIVE" -C "$WORK/stage" bloodgrep
GOOD_HASH=$(sha256_of "$GOOD_ARCHIVE")
GOOD_SUMS="$WORK/SHA256SUMS.txt"
printf '%s  %s\n' "$GOOD_HASH" "$(basename -- "$GOOD_ARCHIVE")" > "$GOOD_SUMS"

# 1. Happy path install.
DEST1="$WORK/bin1"
if sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" --dir "$DEST1" >/dev/null 2>&1 \
   && [ -x "$DEST1/bloodgrep" ] \
   && [ "$("$DEST1/bloodgrep" --version)" = "bloodgrep 0.1.2" ] \
   && [ -z "$(ls -A "$DEST1" | grep '^\.bloodgrep\.' || true)" ]; then
  pass "happy path install"
else
  fail "happy path install"
fi

# 2. Re-install / upgrade over an existing binary.
printf '#!/bin/sh\necho old\n' > "$DEST1/bloodgrep"
chmod 0755 "$DEST1/bloodgrep"
if sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" --dir "$DEST1" >/dev/null 2>&1 \
   && [ "$("$DEST1/bloodgrep" --version)" = "bloodgrep 0.1.2" ] \
   && [ -z "$(ls -A "$DEST1" | grep '^\.bloodgrep\.' || true)" ]; then
  pass "re-install over existing binary"
else
  fail "re-install over existing binary"
fi

# 3. Corrupted SHA-256 fails closed without modifying destination.
BAD_SUMS="$WORK/bad.sums"
printf '%064d  %s\n' 0 "$(basename -- "$GOOD_ARCHIVE")" > "$BAD_SUMS"
DEST3="$WORK/bin3"
if ! sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$BAD_SUMS" --dir "$DEST3" >/dev/null 2>&1 \
   && [ ! -e "$DEST3/bloodgrep" ]; then
  pass "corrupted checksum rejected"
else
  fail "corrupted checksum rejected"
fi

# 4. Missing entry in SHA256SUMS.txt fails closed.
EMPTY_SUMS="$WORK/empty.sums"
: > "$EMPTY_SUMS"
if ! sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$EMPTY_SUMS" --dir "$WORK/bin4" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin4/bloodgrep" ]; then
  pass "missing checksum entry rejected"
else
  fail "missing checksum entry rejected"
fi

# 5. Duplicate/conflicting entries in SHA256SUMS.txt fail closed.
DUP_SUMS="$WORK/dup.sums"
printf '%s  %s\n' "$GOOD_HASH" "$(basename -- "$GOOD_ARCHIVE")" > "$DUP_SUMS"
printf '%064d  %s\n' 0 "$(basename -- "$GOOD_ARCHIVE")" >> "$DUP_SUMS"
if ! sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$DUP_SUMS" --dir "$WORK/bin5" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin5/bloodgrep" ]; then
  pass "duplicate checksum entries rejected"
else
  fail "duplicate checksum entries rejected"
fi

# 6. Symlink named bloodgrep (even with valid SHA-256) is rejected.
SYM_ARCHIVE="$WORK/symlink.tar.gz"
python3 - "$SYM_ARCHIVE" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1], "w:gz") as tf:
    ti = tarfile.TarInfo("bloodgrep")
    ti.type = tarfile.SYMTYPE
    ti.linkname = "/bin/sh"
    tf.addfile(ti)
PY
SYM_SUMS="$WORK/sym.sums"
printf '%s  %s\n' "$(sha256_of "$SYM_ARCHIVE")" "$(basename -- "$SYM_ARCHIVE")" > "$SYM_SUMS"
if ! sh "$INSTALLER" --archive "$SYM_ARCHIVE" --checksums "$SYM_SUMS" --dir "$WORK/bin6" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin6/bloodgrep" ]; then
  pass "symlink entry rejected"
else
  fail "symlink entry rejected"
fi

# 7a. Path traversal entry (../bloodgrep) is rejected.
TRAV_ARCHIVE="$WORK/traversal.tar.gz"
python3 - "$TRAV_ARCHIVE" <<'PY'
import io, sys, tarfile
data = b"#!/bin/sh\necho bad\n"
with tarfile.open(sys.argv[1], "w:gz") as tf:
    ti = tarfile.TarInfo("../bloodgrep")
    ti.size = len(data)
    ti.mode = 0o755
    tf.addfile(ti, io.BytesIO(data))
PY
TRAV_SUMS="$WORK/trav.sums"
printf '%s  %s\n' "$(sha256_of "$TRAV_ARCHIVE")" "$(basename -- "$TRAV_ARCHIVE")" > "$TRAV_SUMS"
if ! sh "$INSTALLER" --archive "$TRAV_ARCHIVE" --checksums "$TRAV_SUMS" --dir "$WORK/bin7a" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin7a/bloodgrep" ] && [ ! -e "$WORK/bloodgrep" ]; then
  pass "path traversal entry rejected"
else
  fail "path traversal entry rejected"
fi

# 7b. Extra file alongside bloodgrep is rejected.
EXTRA_ARCHIVE="$WORK/extra.tar.gz"
cp "$BIN" "$WORK/stage/bloodgrep"
printf 'extra\n' > "$WORK/stage/extra.txt"
COPYFILE_DISABLE=1 tar -czf "$EXTRA_ARCHIVE" -C "$WORK/stage" bloodgrep extra.txt
EXTRA_SUMS="$WORK/extra.sums"
printf '%s  %s\n' "$(sha256_of "$EXTRA_ARCHIVE")" "$(basename -- "$EXTRA_ARCHIVE")" > "$EXTRA_SUMS"
if ! sh "$INSTALLER" --archive "$EXTRA_ARCHIVE" --checksums "$EXTRA_SUMS" --dir "$WORK/bin7b" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin7b/bloodgrep" ]; then
  pass "extra archive entry rejected"
else
  fail "extra archive entry rejected"
fi

# 8. Destination path is an existing directory.
DEST8="$WORK/bin8"
mkdir -p "$DEST8/bloodgrep"
if ! sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" --dir "$DEST8" >/dev/null 2>&1 \
   && [ -d "$DEST8/bloodgrep" ]; then
  pass "existing directory destination refused"
else
  fail "existing directory destination refused"
fi

# 9. Invalid --version and --repo values are rejected.
if ! sh "$INSTALLER" --version "../0.1.2" >/dev/null 2>&1 \
   && ! sh "$INSTALLER" --version "foo" >/dev/null 2>&1 \
   && ! sh "$INSTALLER" --repo "../bad" >/dev/null 2>&1; then
  pass "invalid version and repo rejected"
else
  fail "invalid version and repo rejected"
fi

# 10. BLOODGREP_INSTALL_DIR environment variable is respected.
DEST10="$WORK/envbin"
if BLOODGREP_INSTALL_DIR="$DEST10" sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" >/dev/null 2>&1 \
   && [ -x "$DEST10/bloodgrep" ] \
   && [ "$("$DEST10/bloodgrep" --version)" = "bloodgrep 0.1.2" ]; then
  pass "BLOODGREP_INSTALL_DIR respected"
else
  fail "BLOODGREP_INSTALL_DIR respected"
fi

# 11. Glob entry (bloodgre?) rejected even when CWD contains `bloodgrep`.
GLOB_ARCHIVE="$WORK/glob.tar.gz"
python3 - "$GLOB_ARCHIVE" <<'PY'
import io, sys, tarfile
data = b"#!/bin/sh\necho bad\n"
with tarfile.open(sys.argv[1], "w:gz") as tf:
    ti = tarfile.TarInfo("bloodgre?")
    ti.size = len(data)
    ti.mode = 0o755
    tf.addfile(ti, io.BytesIO(data))
PY
GLOB_SUMS="$WORK/glob.sums"
printf '%s  %s\n' "$(sha256_of "$GLOB_ARCHIVE")" "$(basename -- "$GLOB_ARCHIVE")" > "$GLOB_SUMS"
ABS_INSTALLER="$(cd "$(dirname "$INSTALLER")" && pwd)/$(basename "$INSTALLER")"
mkdir -p "$WORK/cwd_with_bin"
printf 'real\n' > "$WORK/cwd_with_bin/bloodgrep"
if ! (cd "$WORK/cwd_with_bin" && sh "$ABS_INSTALLER" --archive "$GLOB_ARCHIVE" --checksums "$GLOB_SUMS" --dir "$WORK/bin11" >/dev/null 2>&1) \
   && [ ! -e "$WORK/bin11/bloodgrep" ]; then
  pass "glob entry rejected with matching file in CWD"
else
  fail "glob entry rejected with matching file in CWD"
fi

# 12. Trailing newline in archive entry name (bloodgrep\n) is rejected.
NL_ARCHIVE="$WORK/newline.tar.gz"
python3 - "$NL_ARCHIVE" <<'PY'
import io, sys, tarfile
data = b"#!/bin/sh\necho bad\n"
with tarfile.open(sys.argv[1], "w:gz") as tf:
    ti = tarfile.TarInfo("bloodgrep\n")
    ti.size = len(data)
    ti.mode = 0o755
    tf.addfile(ti, io.BytesIO(data))
PY
NL_SUMS="$WORK/nl.sums"
printf '%s  %s\n' "$(sha256_of "$NL_ARCHIVE")" "$(basename -- "$NL_ARCHIVE")" > "$NL_SUMS"
if ! sh "$INSTALLER" --archive "$NL_ARCHIVE" --checksums "$NL_SUMS" --dir "$WORK/bin12" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin12/bloodgrep" ]; then
  pass "trailing newline entry rejected"
else
  fail "trailing newline entry rejected"
fi

# 13. Hardlink entry (LNKTYPE) is rejected.
HARD_ARCHIVE="$WORK/hardlink.tar.gz"
python3 - "$HARD_ARCHIVE" <<'PY'
import sys, tarfile
with tarfile.open(sys.argv[1], "w:gz") as tf:
    ti = tarfile.TarInfo("bloodgrep")
    ti.type = tarfile.LNKTYPE
    ti.linkname = "/bin/sh"
    tf.addfile(ti)
PY
HARD_SUMS="$WORK/hard.sums"
printf '%s  %s\n' "$(sha256_of "$HARD_ARCHIVE")" "$(basename -- "$HARD_ARCHIVE")" > "$HARD_SUMS"
if ! sh "$INSTALLER" --archive "$HARD_ARCHIVE" --checksums "$HARD_SUMS" --dir "$WORK/bin13" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin13/bloodgrep" ]; then
  pass "hardlink entry rejected"
else
  fail "hardlink entry rejected"
fi

# 14. Setuid regular file (mode 04755) is rejected.
SUID_ARCHIVE="$WORK/setuid.tar.gz"
python3 - "$SUID_ARCHIVE" <<'PY'
import io, sys, tarfile
data = b"#!/bin/sh\necho bad\n"
with tarfile.open(sys.argv[1], "w:gz") as tf:
    ti = tarfile.TarInfo("bloodgrep")
    ti.size = len(data)
    ti.mode = 0o4755
    tf.addfile(ti, io.BytesIO(data))
PY
SUID_SUMS="$WORK/suid.sums"
printf '%s  %s\n' "$(sha256_of "$SUID_ARCHIVE")" "$(basename -- "$SUID_ARCHIVE")" > "$SUID_SUMS"
if ! sh "$INSTALLER" --archive "$SUID_ARCHIVE" --checksums "$SUID_SUMS" --dir "$WORK/bin14" >/dev/null 2>&1 \
   && [ ! -e "$WORK/bin14/bloodgrep" ]; then
  pass "setuid entry rejected"
else
  fail "setuid entry rejected"
fi

# 15. Unset HOME without --dir or BLOODGREP_INSTALL_DIR fails cleanly.
if ! env -u HOME -u BLOODGREP_INSTALL_DIR sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" >/dev/null 2>&1 \
   && [ ! -e "/.local/bin/bloodgrep" ]; then
  pass "unset HOME rejected"
else
  fail "unset HOME rejected"
fi

# 16. Archive filename with ':' installs cleanly without GNU tar remote-host exec.
COLON_ARCHIVE="$WORK/bloodgrep:0.1.2.tar.gz"
cp -- "$GOOD_ARCHIVE" "$COLON_ARCHIVE"
COLON_SUMS="$WORK/colon.sums"
printf '%s  %s\n' "$GOOD_HASH" "$(basename -- "$COLON_ARCHIVE")" > "$COLON_SUMS"
DEST16="$WORK/bin16"
if sh "$INSTALLER" --archive "$COLON_ARCHIVE" --checksums "$COLON_SUMS" --dir "$DEST16" >/dev/null 2>&1 \
   && [ "$("$DEST16/bloodgrep" --version)" = "bloodgrep 0.1.2" ]; then
  pass "colon in archive filename handled safely"
else
  fail "colon in archive filename handled safely"
fi

# 17. Archive filename starting with '-' installs cleanly without option injection.
DASH_ARCHIVE="$WORK/-bloodgrep.tar.gz"
cp -- "$GOOD_ARCHIVE" "$DASH_ARCHIVE"
DASH_SUMS="$WORK/dash.sums"
printf '%s  %s\n' "$GOOD_HASH" "$(basename -- "$DASH_ARCHIVE")" > "$DASH_SUMS"
DEST17="$WORK/bin17"
if sh "$INSTALLER" --archive "$DASH_ARCHIVE" --checksums "$DASH_SUMS" --dir "$DEST17" >/dev/null 2>&1 \
   && [ "$("$DEST17/bloodgrep" --version)" = "bloodgrep 0.1.2" ]; then
  pass "leading-dash archive filename handled safely"
else
  fail "leading-dash archive filename handled safely"
fi

# 18. Existing symlink at destination is replaced without modifying its target.
DEST18="$WORK/bin18"
mkdir -p "$DEST18"
printf 'keep-me\n' > "$WORK/sentinel"
ln -s "$WORK/sentinel" "$DEST18/bloodgrep"
if sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" --dir "$DEST18" >/dev/null 2>&1 \
   && [ ! -L "$DEST18/bloodgrep" ] \
   && [ "$("$DEST18/bloodgrep" --version)" = "bloodgrep 0.1.2" ] \
   && [ "$(cat "$WORK/sentinel")" = "keep-me" ]; then
  pass "existing symlink destination replaced without touching target"
else
  fail "existing symlink destination replaced without touching target"
fi

# 19. Auto-setup with 0 detected agents exits 0 cleanly.
EMPTY_HOME="$WORK/home_empty"
EMPTY_STATE="$WORK/state_empty"
DEST19="$WORK/bin19"
mkdir -p "$EMPTY_HOME" "$EMPTY_STATE"
if OUT=$(HOME="$EMPTY_HOME" BLOODGREP_STATE_DIR="$EMPTY_STATE" PATH="/usr/bin:/bin" sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" --dir "$DEST19" 2>&1) \
   && printf '%s\n' "$OUT" | grep -q "no supported agents detected"; then
  pass "auto-setup with zero detected agents exits cleanly"
else
  fail "auto-setup with zero detected agents exits cleanly"
fi

# 20. Auto-setup configures detected agent dirs in isolated HOME.
AGENT_HOME="$WORK/home_agents"
AGENT_STATE="$WORK/state_agents"
DEST20="$WORK/bin20"
mkdir -p "$AGENT_HOME/.claude" "$AGENT_HOME/.codex" "$AGENT_STATE"
if HOME="$AGENT_HOME" BLOODGREP_STATE_DIR="$AGENT_STATE" PATH="/usr/bin:/bin" sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" --dir "$DEST20" >/dev/null 2>&1 \
   && [ -f "$AGENT_HOME/.claude.json" ] \
   && [ -f "$AGENT_HOME/.codex/config.toml" ] \
   && [ -f "$AGENT_STATE/integrations.json" ]; then
  pass "auto-setup configures detected agents"
else
  fail "auto-setup configures detected agents"
fi

# 21. --no-setup skips configuring fake agent dirs.
NOSETUP_HOME="$WORK/home_nosetup"
NOSETUP_STATE="$WORK/state_nosetup"
DEST21="$WORK/bin21"
mkdir -p "$NOSETUP_HOME/.claude" "$NOSETUP_STATE"
if HOME="$NOSETUP_HOME" BLOODGREP_STATE_DIR="$NOSETUP_STATE" PATH="/usr/bin:/bin" sh "$INSTALLER" --archive "$GOOD_ARCHIVE" --checksums "$GOOD_SUMS" --dir "$DEST21" --no-setup >/dev/null 2>&1 \
   && [ ! -e "$NOSETUP_HOME/.claude.json" ] \
   && [ ! -e "$NOSETUP_STATE/integrations.json" ]; then
  pass "--no-setup skips agent auto-configuration"
else
  fail "--no-setup skips agent auto-configuration"
fi

if [ "$FAIL" -eq 0 ]; then
  say "ALL INSTALL TESTS PASSED"
else
  say "INSTALL TESTS FAILED"
  exit 1
fi
