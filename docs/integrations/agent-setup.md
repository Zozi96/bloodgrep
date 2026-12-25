# Delegate spoor Setup to an Agent

Copy and paste the prompt below into Claude Code, Antigravity, Codex, OpenCode, Grok Build, or Hermes Agent to have it install, configure, and verify `spoor` safely.

## Copy-Paste Prompt

```text
Please install and configure spoor for my installed coding agents (Claude Code, Antigravity, Codex, OpenCode, Grok Build, and Hermes Agent) and verify the setup.

Steps:
1. Check if `spoor` is already installed (`command -v spoor && spoor --version`).
   - If not installed, ask me before running the installer script from the internet:
     curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh
   - The installer verifies SHA-256 checksums, installs to ~/.local/bin/spoor, and automatically runs `spoor setup` for detected agents.
   - If ~/.local/bin is not on PATH, tell me the exact export line to add to my shell profile.
2. Run `spoor doctor` to check binary health, daemon status, and every detected agent's configuration.
   - If any agent is listed as "detected, not configured" or reports an error, preview changes with:
     spoor setup --dry-run
   - Then apply them with:
     spoor setup
   - (Do NOT overwrite or delete any unrelated MCP servers, hooks, rules, or settings.)
   - Tell me every follow-up step that setup prints (allow rules in Claude Code, `/hooks` in Codex). Do not take them for me.
3. Verify the MCP server responds with its seven tools (`search_code`, `find_files`, `read_code`, `graph`, `workspace_changes`, `edit_code`, `index_manage`):
   printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | spoor mcp
4. Run `spoor status .` to see whether the current repository has an index.
   - If it has none and is large (500+ files), ask if I want you to run `spoor index`. It writes to the user cache, not to the repository.
5. Summarize what was installed/configured, show the output of `spoor doctor`, and remind me to restart my agent/host if it only loads new MCP servers or plugins at startup.
```

## Verification Checklist

After the agent finishes, confirm:

- [ ] `spoor --version` prints the installed version.
- [ ] `spoor doctor` exits `0` with `ok` for each configured agent.
- [ ] `tools/list` from `spoor mcp` lists `search_code`, `find_files`, `read_code`, `graph`, `workspace_changes`, `edit_code`, and `index_manage`.
- [ ] If you want to undo everything later, run `spoor setup --remove` (or `spoor uninstall`).
