# Set up bloodgrep

## Install the binary

Works on macOS (arm64) and Linux (x86-64 or arm64). The installer downloads the latest release, checks its SHA-256 and puts it in `~/.local/bin`:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
bloodgrep --version
```

`sh -s -- --version X.Y.Z --dir DIR` in place of `sh` picks the version and the folder. If the folder is not on `PATH`, the installer says so.

If it reports that no release is published, build from source. That needs Clang 16+ and [Blood](https://github.com/anomalyco/blood) **0.0.19 exactly**: Blood is pre-alpha and another version may not build bloodgrep. If `blood --version` says something else, tell the user instead of changing their version.

```sh
git clone https://github.com/Zozi96/bloodgrep && cd bloodgrep
./build.sh                                   # produces ./bloodgrep
ln -s "$PWD/bloodgrep" ~/.local/bin/         # or any folder on PATH
```

## Connect the MCP server

`bloodgrep mcp` is a stdio server with one tool, `search_code`. Most hosts take this shape:

```json
{ "mcpServers": { "bloodgrep": { "command": "/absolute/path/to/bloodgrep", "args": ["mcp"] } } }
```

In Claude Code: `claude mcp add --scope user bloodgrep -- /absolute/path/to/bloodgrep mcp`. For other hosts, check their documentation for the file and the key names, which vary.

Use the absolute path of the binary: hosts started from a desktop often do not see the shell's `PATH`. Most hosts load new servers only after a restart.

The server stops a search after 10 seconds and returns an error without results. Index the repo first; if it is so large that searches still run out of time, use `"args": ["mcp", "--timeout", "30"]`. The CLI has no time limit.

## Check that it works

```sh
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | bloodgrep mcp
```

The reply is one line of JSON that names `search_code`.

## Uninstall

```sh
bloodgrep uninstall --dry-run    # preview what would be removed
bloodgrep uninstall              # confirm and remove binary + symlinks
```

`bloodgrep uninstall` removes only the running binary and verified symlinks or hardlinks to it found via `argv[0]`, `PATH`, or `~/.local/bin` (pass `--yes` when not running on a terminal). Remove any MCP server entries from your host configuration and any `<repo>/.bloodgrep/` indexes (`bloodgrep drop <repo>`) separately.
