#!/bin/sh
# POSIX installer for prebuilt bloodgrep binaries.
#
# Usage:
#   curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
#   sh install.sh [--version VER] [--dir DIR] [--repo OWNER/REPO]
#   sh install.sh --archive FILE --checksums FILE [--dir DIR]
#
# Security properties:
#   - Entire script executes inside main() so truncated `curl | sh` streams do nothing.
#   - HTTPS-only (TLS 1.2+) downloads via curl with timeouts (falls back to gh).
#   - Local --archive and --checksums are staged into a private 0700 temp dir once
#     before verification (no TOCTOU across verify/inspect/extract).
#   - Fail-closed SHA-256 verification against SHA256SUMS.txt before tar runs;
#     hashes and tarballs are passed via stdin so `-` and `:` cannot trigger
#     option parsing or GNU tar remote-host execution.
#   - Pre-extraction archive inspection via temp files (no globbing, preserves
#     newlines): allows only a single regular file named `bloodgrep` (or
#     `./bloodgrep`) with no setuid/setgid/sticky bits, symlinks, hardlinks,
#     directories, extra members, absolute paths, or `..` segments.
#   - Same-directory atomic replacement via mktemp + mv; refuses to overwrite
#     an existing directory.
set -eu

say() { printf '%s\n' "$*"; }
err() { printf 'bloodgrep-install: %s\n' "$*" >&2; }
die() { err "$*"; exit 1; }

usage() {
  cat <<'EOF'
usage: install.sh [options]
  --version VER      Install exact X.Y.Z (or vX.Y.Z / "latest"; default: BLOODGREP_VERSION or latest)
  --dir DIR          Install directory (default: BLOODGREP_INSTALL_DIR or $HOME/.local/bin)
  --repo OWNER/REPO  GitHub repository (default: BLOODGREP_REPO or Zozi96/bloodgrep)
  --archive FILE     Install from a local .tar.gz archive instead of downloading
  --checksums FILE   Local SHA256SUMS.txt to verify --archive against
  --no-setup         Install only the binary without auto-configuring agents
  -h, --help         Show this help
EOF
}

is_semver() {
  case "$1" in
    *[!0-9.]*|""|.*|*.|*..*) return 1 ;;
  esac
  old_ifs=$IFS
  IFS=.
  # shellcheck disable=SC2086
  set -- $1
  IFS=$old_ifs
  [ $# -eq 3 ] || return 1
  for seg in "$1" "$2" "$3"; do
    case "$seg" in
      ""|0[0-9]*) return 1 ;;
    esac
  done
  return 0
}

is_repo_slug() {
  case "$1" in
    ""|*..*|*/*/*|*[!A-Za-z0-9._/-]*|/*|*/) return 1 ;;
  esac
  case "$1" in
    */*) return 0 ;;
    *) return 1 ;;
  esac
}

is_hex64() {
  [ "${#1}" -eq 64 ] || return 1
  case "$1" in
    *[!0-9a-fA-F]*) return 1 ;;
    *) return 0 ;;
  esac
}

to_lower() {
  printf '%s' "$1" | tr 'A-F' 'a-f'
}

sha256_file() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum < "$1" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 < "$1" | awk '{print $1}'
  else
    die "need sha256sum or shasum to verify download checksum"
  fi
}

detect_target() {
  os=$(uname -s)
  arch=$(uname -m)
  case "$os:$arch" in
    Darwin:arm64|Darwin:aarch64) printf 'macos-arm64' ;;
    Linux:x86_64|Linux:amd64) printf 'linux-x86_64' ;;
    Linux:aarch64|Linux:arm64) printf 'linux-arm64' ;;
    *) die "unsupported platform: $os $arch (supported: macOS arm64, Linux x86_64, Linux arm64)" ;;
  esac
}

resolve_latest_version() {
  repo=$1
  tag=""
  if command -v curl >/dev/null 2>&1; then
    effective=$(curl --proto '=https' --tlsv1.2 --connect-timeout 15 --max-time 60 -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/$repo/releases/latest") || effective=""
    case "$effective" in
      */releases/tag/*)
        tag=${effective##*/releases/tag/}
        tag=${tag%%\?*}
        tag=${tag%%\#*}
        ;;
    esac
  fi
  if [ -z "$tag" ] && command -v gh >/dev/null 2>&1; then
    tag=$(gh release view --repo "$repo" --json tagName --jq .tagName 2>/dev/null) || tag=""
  fi
  [ -n "$tag" ] || die "no releases published yet for $repo (or unable to resolve latest release)"
  ver=${tag#v}
  is_semver "$ver" || die "latest release tag '$tag' from $repo is not a valid semver (expected vX.Y.Z)"
  printf '%s' "$ver"
}

download_file() {
  url=$1
  out=$2
  repo=$3
  tag=$4
  asset=$5
  if command -v curl >/dev/null 2>&1; then
    curl --proto '=https' --tlsv1.2 --connect-timeout 15 --max-time 300 -fsSL "$url" -o "$out" || die "failed to download $url"
  elif command -v gh >/dev/null 2>&1; then
    gh release download "$tag" --repo "$repo" --pattern "$asset" --output "$out" || die "failed to download $asset from $repo ($tag)"
  else
    die "need curl (or gh) to download release assets"
  fi
}

verify_checksum() {
  archive_path=$1
  checksums_path=$2
  expected_name=$3

  matches=0
  expected_hash=""
  while IFS= read -r raw_line || [ -n "$raw_line" ]; do
    line=$(printf '%s' "$raw_line" | tr -d '\r')
    case "$line" in
      "") continue ;;
    esac
    # Match exact "<64-hex>  <basename>" format (two spaces, no path prefix).
    hash_part=${line%%  *}
    rest=${line#*  }
    if [ "$hash_part" = "$line" ]; then
      continue
    fi
    if [ "$rest" = "$expected_name" ]; then
      is_hex64 "$hash_part" || die "malformed SHA-256 entry for $expected_name in checksums file"
      hash_lower=$(to_lower "$hash_part")
      matches=$((matches + 1))
      if [ "$matches" -gt 1 ]; then
        die "duplicate or conflicting SHA-256 entries for $expected_name in checksums file"
      fi
      expected_hash=$hash_lower
    fi
  done < "$checksums_path"

  [ "$matches" -eq 1 ] || die "expected exactly 1 SHA-256 entry for $expected_name, found $matches"
  actual_hash=$(to_lower "$(sha256_file "$archive_path")")
  is_hex64 "$actual_hash" || die "failed to compute valid SHA-256 digest for $archive_path"
  [ "$actual_hash" = "$expected_hash" ] || die "SHA-256 mismatch for $expected_name (expected $expected_hash, got $actual_hash)"
}

inspect_archive() {
  archive_path=$1
  tmp_dir=$2
  names_file="$tmp_dir/names.txt"
  details_file="$tmp_dir/details.txt"

  tar -tzf - < "$archive_path" > "$names_file" || die "failed to list archive contents"
  name_lines=$(wc -l < "$names_file" | tr -d ' ')
  [ "$name_lines" -eq 1 ] || die "archive must contain exactly 1 entry (found $name_lines lines)"

  count=0
  while IFS= read -r entry || [ -n "$entry" ]; do
    count=$((count + 1))
    case "$entry" in
      bloodgrep|./bloodgrep) ;;
      *)
        die "unexpected or unsafe entry in archive: $entry (expected only bloodgrep)"
        ;;
    esac
  done < "$names_file"
  [ "$count" -eq 1 ] || die "archive must contain exactly 1 entry (found $count)"

  tar -tvzf - < "$archive_path" > "$details_file" || die "failed to inspect archive entry metadata"
  detail_lines=$(wc -l < "$details_file" | tr -d ' ')
  [ "$detail_lines" -eq 1 ] || die "expected 1 archive metadata line, found $detail_lines"

  dcount=0
  while IFS= read -r dline || [ -n "$dline" ]; do
    dcount=$((dcount + 1))
    case "$dline" in
      *'->'*|*'link to'*)
        die "archive entry must not be a link: $dline"
        ;;
    esac
    mode=${dline%%[ 	]*}
    case "$mode" in
      -[r-][w-][x-][r-][w-][x-][r-][w-][x-]) ;;
      *)
        die "archive entry has unsafe type or mode: $dline"
        ;;
    esac
  done < "$details_file"
  [ "$dcount" -eq 1 ] || die "expected 1 archive metadata line, found $dcount"
}

main() {
  VERSION=${BLOODGREP_VERSION:-latest}
  if [ -n "${BLOODGREP_INSTALL_DIR:-}" ]; then
    INSTALL_DIR=$BLOODGREP_INSTALL_DIR
  elif [ -n "${HOME:-}" ]; then
    INSTALL_DIR="$HOME/.local/bin"
  else
    INSTALL_DIR=""
  fi
  REPO=${BLOODGREP_REPO:-Zozi96/bloodgrep}
  LOCAL_ARCHIVE=""
  LOCAL_CHECKSUMS=""
  NO_SETUP=${BLOODGREP_NO_SETUP:-0}

  while [ $# -gt 0 ]; do
    case "$1" in
      --version)
        [ $# -ge 2 ] || die "--version requires a value"
        VERSION=$2
        shift 2
        ;;
      --version=*)
        VERSION=${1#--version=}
        shift
        ;;
      --dir)
        [ $# -ge 2 ] || die "--dir requires a value"
        INSTALL_DIR=$2
        shift 2
        ;;
      --dir=*)
        INSTALL_DIR=${1#--dir=}
        shift
        ;;
      --repo)
        [ $# -ge 2 ] || die "--repo requires a value"
        REPO=$2
        shift 2
        ;;
      --repo=*)
        REPO=${1#--repo=}
        shift
        ;;
      --archive)
        [ $# -ge 2 ] || die "--archive requires a value"
        LOCAL_ARCHIVE=$2
        shift 2
        ;;
      --archive=*)
        LOCAL_ARCHIVE=${1#--archive=}
        shift
        ;;
      --checksums)
        [ $# -ge 2 ] || die "--checksums requires a value"
        LOCAL_CHECKSUMS=$2
        shift 2
        ;;
      --checksums=*)
        LOCAL_CHECKSUMS=${1#--checksums=}
        shift
        ;;
      --no-setup)
        NO_SETUP=1
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        die "unknown option: $1 (try --help)"
        ;;
    esac
  done

  [ -n "$INSTALL_DIR" ] || die "install directory is empty (set --dir, BLOODGREP_INSTALL_DIR, or HOME)"
  is_repo_slug "$REPO" || die "invalid repository slug: $REPO"

  if [ -n "$LOCAL_ARCHIVE" ] && [ -z "$LOCAL_CHECKSUMS" ]; then
    die "--archive requires --checksums"
  fi
  if [ -z "$LOCAL_ARCHIVE" ] && [ -n "$LOCAL_CHECKSUMS" ]; then
    die "--checksums requires --archive"
  fi

  if [ "$VERSION" != "latest" ]; then
    VERSION=${VERSION#v}
    is_semver "$VERSION" || die "invalid version: $VERSION (expected X.Y.Z, vX.Y.Z, or latest)"
  fi

  DEST="$INSTALL_DIR/bloodgrep"
  if [ -d "$DEST" ]; then
    die "destination $DEST is an existing directory; refusing to overwrite"
  fi

  TMP=$(mktemp -d "${TMPDIR:-/tmp}/bloodgrep-install.XXXXXX")
  case "$TMP" in
    /*|./*) ;;
    *) TMP="./$TMP" ;;
  esac
  chmod 0700 "$TMP"
  TMP_DEST=""
  cleanup() {
    rc=$?
    if [ -n "${TMP_DEST:-}" ] && [ -e "$TMP_DEST" ]; then
      rm -f -- "$TMP_DEST"
    fi
    TMP_DEST=""
    if [ -n "${TMP:-}" ] && [ -d "$TMP" ]; then
      rm -rf -- "$TMP"
    fi
    TMP=""
    return "$rc"
  }
  trap cleanup EXIT
  trap 'cleanup; exit 130' INT
  trap 'cleanup; exit 143' TERM
  trap 'cleanup; exit 129' HUP

  if [ -n "$LOCAL_ARCHIVE" ]; then
    [ -f "$LOCAL_ARCHIVE" ] || die "archive not found: $LOCAL_ARCHIVE"
    [ -f "$LOCAL_CHECKSUMS" ] || die "checksums file not found: $LOCAL_CHECKSUMS"
    ARCHIVE_NAME=$(basename -- "$LOCAL_ARCHIVE")
    ARCHIVE_PATH="$TMP/archive.tar.gz"
    CHECKSUMS_PATH="$TMP/SHA256SUMS.txt"
    cp -- "$LOCAL_ARCHIVE" "$ARCHIVE_PATH"
    cp -- "$LOCAL_CHECKSUMS" "$CHECKSUMS_PATH"
  else
    TARGET=$(detect_target)
    if [ "$VERSION" = "latest" ]; then
      VERSION=$(resolve_latest_version "$REPO")
    fi
    TAG="v$VERSION"
    ARCHIVE_NAME="bloodgrep-${VERSION}-${TARGET}.tar.gz"
    BASE_URL="https://github.com/$REPO/releases/download/$TAG"
    ARCHIVE_PATH="$TMP/$ARCHIVE_NAME"
    CHECKSUMS_PATH="$TMP/SHA256SUMS.txt"

    say "Downloading bloodgrep $TAG ($TARGET)..."
    download_file "$BASE_URL/$ARCHIVE_NAME" "$ARCHIVE_PATH" "$REPO" "$TAG" "$ARCHIVE_NAME"
    download_file "$BASE_URL/SHA256SUMS.txt" "$CHECKSUMS_PATH" "$REPO" "$TAG" "SHA256SUMS.txt"
  fi

  verify_checksum "$ARCHIVE_PATH" "$CHECKSUMS_PATH" "$ARCHIVE_NAME"
  inspect_archive "$ARCHIVE_PATH" "$TMP"

  mkdir -p -- "$INSTALL_DIR"
  mkdir -p -- "$TMP/extract"
  tar -xzf - -C "$TMP/extract" < "$ARCHIVE_PATH"

  EXTRACTED="$TMP/extract/bloodgrep"
  [ -f "$EXTRACTED" ] && [ ! -L "$EXTRACTED" ] || die "extracted bloodgrep is not a regular file"

  TMP_DEST=$(mktemp "$INSTALL_DIR/.bloodgrep.XXXXXX")
  case "$TMP_DEST" in
    /*|./*) ;;
    *) TMP_DEST="./$TMP_DEST" ;;
  esac
  cp -- "$EXTRACTED" "$TMP_DEST"
  chmod 0755 "$TMP_DEST"
  [ ! -d "$DEST" ] || die "destination $DEST is an existing directory; refusing to overwrite"
  mv -f -- "$TMP_DEST" "$DEST"
  TMP_DEST=""

  installed_version=$("$DEST" --version 2>/dev/null) || die "installed binary failed to run: $DEST --version"
  say "Installed $installed_version to $DEST"

  if [ "$NO_SETUP" != "1" ]; then
    say ""
    if "$DEST" setup; then
      :
    else
      err "warning: agent auto-setup reported an issue; re-run '$DEST setup' or '$DEST doctor' to inspect"
    fi
  fi

  case ":${PATH:-}:" in
    *":$INSTALL_DIR:"*) ;;
    *)
      say ""
      say "Note: $INSTALL_DIR is not in your PATH. Add it with:"
      say "  export PATH=\"$INSTALL_DIR:\$PATH\""
      ;;
  esac
}

main "$@"
