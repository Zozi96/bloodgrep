# Set up bloodgrep

## Install the binary (and auto-configure agents)

Works on macOS (arm64) and Linux (x86-64 or arm64). The installer downloads the latest release, verifies its SHA-256 checksum, installs `bloodgrep` to `~/.local/bin`, and automatically runs `bloodgrep setup` for any detected agents (Claude Code, Antigravity, Codex, OpenCode, Grok Build, Hermes Agent):

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
bloodgrep --version
bloodgrep doctor
```

Pass `sh -s -- --no-setup` to install only the binary without configuring agents. Pass `--version X.Y.Z --dir DIR` to pick a specific version and directory.

If no release is published yet, build from source. That needs Clang 16+ and [Blood](https://github.com/anomalyco/blood) **0.0.21 exactly**: Blood is pre-alpha and another version may not build bloodgrep. If `blood --version` reports another version, tell the user instead of changing it.

```sh
git clone https://github.com/Zozi96/bloodgrep && cd bloodgrep
./build.sh                                   # produces ./bloodgrep
ln -s "$PWD/bloodgrep" ~/.local/bin/         # or any folder on PATH
bloodgrep setup
```

## Manage agent integrations

```sh
bloodgrep setup                                 # auto-detect and configure installed agents (user scope)
bloodgrep setup --agent claude,codex --dry-run  # preview changes for specific agents
bloodgrep setup --scope project --dir /path/to/repo
bloodgrep doctor                                # verify binary, daemon, index, and agent configs
bloodgrep setup --remove                        # cleanly remove bloodgrep-managed entries
```

For agent-delegated setup prompts, the full capability matrix, and manual step-by-step instructions for all 6 agents, see `docs/integrations/README.md`, `docs/integrations/agent-setup.md`, and `docs/integrations/manual-setup.md`.

## Connect the MCP server

`bloodgrep mcp` is a stdio server exposing four tools with MCP annotations: `search_code` (full CLI parity), `index_repo`, `index_status`, and `drop_index`. Most hosts take this shape:

```json
{ "mcpServers": { "bloodgrep": { "command": "/absolute/path/to/bloodgrep", "args": ["mcp"] } } }
```

Use the absolute path of the binary: hosts started from a desktop often do not see the shell's `PATH`. Most hosts load new servers only after a restart.

The server stops a search after 10 seconds (`index_repo` gets at least 60 seconds) and returns an error without results. Index the repo first; if it is so large that searches still time out, use `"args": ["mcp", "--timeout", "30"]`. The CLI has no time limit.

## Check that it works

```sh
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | bloodgrep mcp
```

The reply is one line of JSON listing `search_code`, `index_repo`, `index_status`, and `drop_index`.

## Uninstall

```sh
bloodgrep uninstall --dry-run              # preview binary, symlinks, and integration cleanup
bloodgrep uninstall                        # confirm and remove binary + recorded integrations
bloodgrep uninstall --keep-integrations    # remove only the binary and symlinks
```

`bloodgrep uninstall` removes the running binary, verified symlinks or hardlinks found via `argv[0]`, `PATH`, or `~/.local/bin`, and (unless `--keep-integrations` is passed) only the agent integration entries recorded by `bloodgrep setup`. Repository `<repo>/.bloodgrep/` indexes are left untouched (`bloodgrep drop <repo>` removes one).
