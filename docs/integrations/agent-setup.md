# Delegate bloodgrep Setup to an Agent

Copy and paste the prompt below into Claude Code, Antigravity, Codex, OpenCode, Grok Build, or Hermes Agent to have it install, configure, and verify `bloodgrep` safely.

## Copy-Paste Prompt

```text
Please install and configure bloodgrep for my installed coding agents (Claude Code, Antigravity, Codex, OpenCode, Grok Build, and Hermes Agent) and verify the setup.

Steps:
1. Check if `bloodgrep` is already installed (`command -v bloodgrep && bloodgrep --version`).
   - If not installed, ask me before running the installer script from the internet:
     curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
   - The installer verifies SHA-256 checksums, installs to ~/.local/bin/bloodgrep, and automatically runs `bloodgrep setup` for detected agents.
   - If ~/.local/bin is not on PATH, tell me the exact export line to add to my shell profile.
2. Run `bloodgrep doctor` to check binary health, daemon status, and every detected agent's configuration.
   - If any agent is listed as "detected, not configured" or reports an error, preview changes with:
     bloodgrep setup --dry-run
   - Then apply them with:
     bloodgrep setup
   - (Do NOT overwrite or delete any unrelated MCP servers, hooks, rules, or settings.)
3. Verify the MCP server responds with all four tools (`search_code`, `index_repo`, `index_status`, `drop_index`):
   printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | bloodgrep mcp
4. Confirm whether the current repository is large (2,000+ files) or already has `.bloodgrep/`.
   - Do NOT create `.bloodgrep/` without asking me first.
   - If it is large and unindexed, ask if I want you to run `bloodgrep index` (and ensure `.bloodgrep/` is in `.gitignore`).
5. Summarize what was installed/configured, show the output of `bloodgrep doctor`, and remind me to restart my agent/host if it only loads new MCP servers or plugins at startup.
```

## Verification Checklist

After the agent finishes, confirm:

- [ ] `bloodgrep --version` prints the installed version.
- [ ] `bloodgrep doctor` exits `0` with `ok` for each configured agent.
- [ ] `tools/list` from `bloodgrep mcp` lists `search_code`, `index_repo`, `index_status`, and `drop_index`.
- [ ] If you want to undo everything later, run `bloodgrep setup --remove` (or `bloodgrep uninstall`).
