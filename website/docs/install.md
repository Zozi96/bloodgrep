---
description: "Install bloodgrep: one-line installer with checksum verification, from-source build with pinned Blood 0.0.21, doctor, uninstall."
sidebar_position: 2
---

# Install

## Prebuilt binary (recommended)

No Blood or Clang required:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
```

This downloads the latest release for macOS arm64, Linux x86-64, or Linux
arm64, verifies its SHA-256 checksum against `SHA256SUMS.txt`, installs
`bloodgrep` to `~/.local/bin/bloodgrep`, and automatically runs
`bloodgrep setup` for any detected agents. Pass `--no-setup` or set
`BLOODGREP_NO_SETUP=1` to install only the binary.

Customize version, destination, or setup behavior:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh -s -- --version 0.2.0 --dir /usr/local/bin --no-setup
# or: BLOODGREP_VERSION=0.2.0 BLOODGREP_INSTALL_DIR=/usr/local/bin BLOODGREP_NO_SETUP=1
```

## From source

Requires Blood **0.0.21** (pinned) and Clang 16+:

```sh
git clone https://github.com/Zozi96/bloodgrep.git && cd bloodgrep
blood pkg fetch
./build.sh            # produces ./bloodgrep
```

There are no custom C or Rust files: the regex engine, directory walker, and
filesystem watcher are Blood packages pinned in `package.lock`.

## Verify

```sh
bloodgrep --version   # bloodgrep 0.2.0
bloodgrep doctor      # audits binary, daemon, and agent integrations
```

## Uninstall

```sh
bloodgrep uninstall            # removes integrations (unless --keep-integrations), stops the daemon, removes the binary
bloodgrep uninstall --dry-run  # preview everything first
```
