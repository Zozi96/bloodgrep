# Manual Setup Guide

This guide walks through configuring `spoor` manually for each of the 6 supported agents, without running `spoor setup`.

> Replace `/ABS/PATH/TO/spoor` with the actual absolute path (`command -v spoor`). Desktop apps often ignore your shell's `PATH`.

## Prerequisites

Install the binary without running auto-setup:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh -s -- --no-setup
command -v spoor && spoor --version
```

Or build from source with Clang 16+ and **Blood 0.0.22** (exact pin):

```sh
git clone https://github.com/Zozi96/spoor && cd spoor
./build.sh
ln -s "$PWD/spoor" ~/.local/bin/spoor
```

---

## 1. Claude Code

### Option A: Marketplace / Plugin

This repository ships `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.mcp.json`, `hooks/hooks.json`, and `skills/spoor/`.

```sh
claude plugin marketplace add Zozi96/spoor
claude plugin install spoor@spoor
```

### Option B: Standalone Manual Config

1. **MCP server** (`~/.claude.json` or project `.mcp.json`):
   ```sh
   claude mcp add --scope user spoor -- /ABS/PATH/TO/spoor mcp
   ```
   Or JSON:
   ```json
   {
     "mcpServers": {
       "spoor": { "command": "/ABS/PATH/TO/spoor", "args": ["mcp"] }
     }
   }
   ```
2. **Hooks** (merge into `~/.claude/settings.json` or project `.claude/settings.json`):
   Copy the `"hooks"` object from [`hooks/hooks.json`](../../hooks/hooks.json) and replace `spoor` with `'/ABS/PATH/TO/spoor'`.
3. **Skill**: Copy `skills/spoor/` to `~/.claude/skills/spoor/` (or `.claude/skills/spoor/`), or run `npx skills add Zozi96/spoor`.
4. **Rule**: Copy `integrations/antigravity/rules/AGENTS.md` to `~/.claude/rules/spoor.md` (or `.claude/rules/spoor.md`).

**Removal:** Remove the `spoor` entry from `mcpServers`, remove the `spoor hook` handlers from `settings.json`, and delete `skills/spoor/` and `rules/spoor.md` (or run `claude plugin uninstall spoor@spoor`).

---

## 2. Antigravity

Antigravity loads native plugins from `~/.gemini/config/plugins/<name>/` (user scope) or `.agents/plugins/<name>/` (project scope). Native plugins **must** keep `hooks.json` at the plugin root.

1. Copy the self-contained bundle:
   ```sh
   mkdir -p ~/.gemini/config/plugins
   cp -r integrations/antigravity ~/.gemini/config/plugins/spoor
   ```
   (For project scope, copy into `.agents/plugins/spoor`.)
2. Replace `"spoor"` with `"/ABS/PATH/TO/spoor"` in:
   - `~/.gemini/config/plugins/spoor/mcp_config.json`
   - `~/.gemini/config/plugins/spoor/hooks.json`
3. Restart Antigravity (or reload plugins).

**Removal:** Delete `~/.gemini/config/plugins/spoor/` (or `.agents/plugins/spoor/`).

---

## 3. Codex

### Option A: Marketplace / Plugin

This repo includes `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `plugin.json` (Agent Plugins 1.0), `mcp.json`, `.mcp.json`, `hooks/codex-hooks.json`, and `skills/spoor/`.

```sh
codex plugin marketplace add Zozi96/spoor
codex plugin add spoor@spoor
```

### Option B: Standalone Manual Config

1. **MCP server** (add to `~/.codex/config.toml` or project `.codex/config.toml`):
   ```toml
   [mcp_servers.spoor]
   command = "/ABS/PATH/TO/spoor"
   args = ["mcp"]
   ```
   (Or run `codex mcp add spoor -- /ABS/PATH/TO/spoor mcp`.)
2. **Hooks** (merge into `~/.codex/hooks.json` or `.codex/hooks.json`):
   Copy [`hooks/codex-hooks.json`](../../hooks/codex-hooks.json) and replace `spoor` with `'/ABS/PATH/TO/spoor'`.
3. **Skill**: Copy `skills/spoor/` to `~/.codex/skills/spoor/` (or project `.agents/skills/spoor/`).
4. **Rule block**: Append the contents of `integrations/antigravity/rules/AGENTS.md` inside `<!-- spoor:start -->` / `<!-- spoor:end -->` markers in `~/.codex/AGENTS.md` (or project `AGENTS.md`).

**Removal:** Delete `[mcp_servers.spoor]` from `config.toml`, remove `spoor hook` entries from `hooks.json`, delete `skills/spoor/`, and remove the `<!-- spoor:start --> ... <!-- spoor:end -->` block from `AGENTS.md`.

---

## 4. OpenCode

1. **Plugin**: Copy `integrations/opencode/` (`package.json`, `index.js`) to `~/.config/opencode/plugins/spoor/` (or project `.opencode/plugins/spoor/`). In `index.js`, replace `"spoor"` in `const SPOOR_BIN = process.env.SPOOR_BIN || "spoor";` with your absolute binary path.
2. **Config** (`~/.config/opencode/opencode.json` or `opencode.jsonc`; project `opencode.json`):
   - **V2 schema (default):**
     ```json
     {
       "mcp": {
         "servers": {
           "spoor": {
             "type": "local",
             "command": ["/ABS/PATH/TO/spoor", "mcp"],
             "codemode": false
           }
         }
       },
       "plugins": ["/ABS/HOME/.config/opencode/plugins/spoor"]
     }
     ```
   - **V1 schema (legacy):**
     ```json
     {
       "mcp": {
         "spoor": {
           "type": "local",
           "command": ["/ABS/PATH/TO/spoor", "mcp"],
           "enabled": true
         }
       },
       "plugin": ["/ABS/HOME/.config/opencode/plugins/spoor"]
     }
     ```
3. **Skill**: Copy `skills/spoor/` to `~/.config/opencode/skills/spoor/` (or `.opencode/skills/spoor/`).

**Removal:** Remove `spoor` from `mcp.servers` (or `mcp`) and `plugins` (or `plugin`), and delete `plugins/spoor/` and `skills/spoor/`.

---

## 5. Grok Build (TUI + Desktop App)

### TUI (`~/.grok/` or `$GROK_HOME`, project `.grok/`)

1. **MCP server** (`~/.grok/config.toml`):
   ```toml
   [mcp_servers.spoor]
   command = "/ABS/PATH/TO/spoor"
   args = ["mcp"]
   ```
   (Or `grok mcp add spoor -- /ABS/PATH/TO/spoor mcp`.)
2. **Hooks** (`~/.grok/hooks/spoor.json`):
   ```json
   {
     "hooks": {
       "PreToolUse": [
         {
           "matcher": "Bash|Grep",
           "hooks": [
             { "type": "command", "command": "'/ABS/PATH/TO/spoor' hook pre-tool --agent grok", "timeout": 5 }
           ]
         }
       ],
       "SessionStart": [
         {
           "hooks": [
             { "type": "command", "command": "'/ABS/PATH/TO/spoor' hook session-start --agent grok", "timeout": 10 }
           ]
         }
       ]
     }
   }
   ```
3. **Skill**: Copy `skills/spoor/` to `~/.grok/skills/spoor/`.
4. **Rule**: Copy `integrations/antigravity/rules/AGENTS.md` to `~/.grok/rules/spoor.md`.

### Desktop App / Agents Window (`~/.cursor/`, when installed)

1. Copy `.cursor-plugin/plugin.json`, `.mcp.json`, `hooks/hooks.json`, and `skills/spoor/` into `~/.cursor/plugins/local/spoor/` (replacing `spoor` with the absolute binary path and `--agent grok`).
2. Alternatively, add `spoor` to `~/.cursor/mcp.json` and hooks to `~/.cursor/hooks.json`.
3. For project scope inside a repo using `.cursor/`, add `.cursor/mcp.json` and `.cursor/rules/spoor.mdc`.

> **Deduplication:** Grok also reads Claude Code hooks automatically. When `${GROK_HOME:-$HOME/.grok}/hooks/spoor.json` exists and `GROK_HOOK_EVENT` is set, the Claude hook exits silently so hooks do not fire twice.

**Removal:** Remove `[mcp_servers.spoor]` from `config.toml`, delete `hooks/spoor.json`, `skills/spoor/`, `rules/spoor.md`, and any `~/.cursor/plugins/local/spoor/` / `~/.cursor/mcp.json` / `~/.cursor/hooks.json` entries.

---

## 6. Hermes Agent

Hermes runs the zero-dependency Python plugin across CLI, TUI, and gateway surfaces (avoiding surface gaps of shell hooks).

1. **Plugin**: Copy `integrations/hermes/` (`plugin.yaml`, `__init__.py`) to `$HERMES_HOME/plugins/spoor/` (default `~/.hermes/plugins/spoor/`, project `.hermes/plugins/spoor/`). In `__init__.py`, replace `"spoor"` in `SPOOR_BIN = os.environ.get("SPOOR_BIN", "spoor")` with your absolute binary path.
2. **Config** (merge into `$HERMES_HOME/config.yaml`):
   ```yaml
   mcp_servers:
     spoor:
       command: "/ABS/PATH/TO/spoor"
       args:
         - "mcp"

   plugins:
     enabled:
       - spoor
   ```
3. **Skill**: Copy `skills/spoor/` to `$HERMES_HOME/skills/spoor/`.
4. **Project rules (optional)**: Add `integrations/antigravity/rules/AGENTS.md` inside `<!-- spoor:start -->` / `<!-- spoor:end -->` markers in the repo's `AGENTS.md`.

**Removal:** Remove `spoor:` under `mcp_servers:` and `- spoor` under `plugins.enabled:` in `config.yaml`, then delete `plugins/spoor/` and `skills/spoor/`.

---

## Verify Any Setup

```sh
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | spoor mcp
spoor doctor
```
