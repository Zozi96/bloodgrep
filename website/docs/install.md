---
description: "Install spoor: one-line installer with checksum verification, from-source build with pinned Blood 0.0.23, doctor, uninstall."
sidebar_position: 3
---

# Install

## Prebuilt binary (recommended)

No Blood or Clang required:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh
```

<Trail
  stops={[
    {title: 'Download', body: 'The latest release for macOS arm64, Linux x86-64 or Linux arm64'},
    {title: 'Verify', body: <>Its SHA-256 checksum, against <code>SHA256SUMS.txt</code></>},
    {title: 'Install', body: <>To <code>~/.local/bin/spoor</code></>},
    {title: 'Set up', body: <>Runs <code>spoor setup</code> for any detected agents</>},
  ]}
/>

Pass `--no-setup` or set
`SPOOR_NO_SETUP=1` to install only the binary.

Customize version, destination, or setup behavior:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh -s -- --version X.Y.Z --dir /usr/local/bin --no-setup
# or: SPOOR_VERSION=X.Y.Z SPOOR_INSTALL_DIR=/usr/local/bin SPOOR_NO_SETUP=1
```

## From source

Requires Blood **0.0.23** (pinned) and Clang 16+:

```sh
git clone https://github.com/Zozi96/spoor.git && cd spoor
blood pkg fetch
./build.sh            # produces ./spoor
```

There are no custom C or Rust files: the regex engine, directory walker, and
filesystem watcher are Blood packages pinned in `package.lock`.

## Verify

```sh
spoor --version   # confirm the binary runs
spoor doctor      # audits binary, daemon, and agent integrations
```

## Uninstall

```sh
spoor uninstall            # removes integrations (unless --keep-integrations), stops the daemon, removes the binary
spoor uninstall --dry-run  # preview everything first
```
