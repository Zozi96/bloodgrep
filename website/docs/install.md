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

## Windows x64 (beta)

Windows x64 ships as a **beta** archive (`spoor-X.Y.Z-windows-x86_64-beta.zip`) built on Blood `0.0.23`'s experimental Windows target. There is no `install.sh` equivalent on Windows; download, verify with `Get-FileHash`, unpack with `Expand-Archive`, and add the folder to `PATH`:

```powershell
$ver = "X.Y.Z"
$archive = "spoor-$ver-windows-x86_64-beta.zip"
$base = "https://github.com/Zozi96/spoor/releases/download/v$ver"
$dir = "$env:LOCALAPPDATA\Programs\spoor"

Invoke-WebRequest "$base/$archive" -OutFile $archive
Invoke-WebRequest "$base/SHA256SUMS.txt" -OutFile SHA256SUMS.txt

$expected = ((Select-String -Path SHA256SUMS.txt -Pattern "\s$([regex]::Escape($archive))$").Line -split '\s+')[0].ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 -Path $archive).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw "SHA-256 mismatch: $actual != $expected" }

New-Item -ItemType Directory -Force -Path $dir | Out-Null
Expand-Archive -Path $archive -DestinationPath $dir -Force
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$dir*") {
  [Environment]::SetEnvironmentVariable("Path", "$userPath;$dir", "User")
}
& "$dir\spoor.exe" --version
& "$dir\spoor.exe" doctor
```

**Beta limits:**
- Blood `0.0.23`'s Windows x64 build is experimental.
- `install.sh` and `tests/test_install.sh` are POSIX-only.
- Creating symlinks without Developer Mode / elevated privilege is unavailable; symlink-specific unit checks are probed and skipped when Windows denies symlink creation, and POSIX `chmod` / newline-in-filename checks do not apply to NTFS.
- Runtime files and indexes default to `%LOCALAPPDATA%\spoor\indexes` (override with `SPOOR_CACHE_DIR` or `spoor index --local`).

## From source

Requires Blood **0.0.23** (pinned) and Clang 16+:

```sh
git clone https://github.com/Zozi96/spoor.git && cd spoor
blood pkg fetch
./build.sh            # produces ./spoor
```

On Windows x64, load the Visual Studio C++ Build Tools environment (`vcvars64.bat`), add LLVM (`clang.exe`) and the pinned Blood **0.0.23** Windows x64 archive to `PATH`, then run:

```sh
blood pkg fetch
blood check
blood build spoor.main --release -o ./spoor.exe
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
