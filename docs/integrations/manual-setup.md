# Manual Setup Guide

This guide walks through configuring `bloodgrep` manually for each of the 6 supported agents, without running `bloodgrep setup`.

> Replace `/ABS/PATH/TO/bloodgrep` with the actual absolute path (`command -v bloodgrep`). Desktop apps often ignore your shell's `PATH`.

## Prerequisites

Install the binary without running auto-setup:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh -s -- --no-setup
command -v bloodgrep && bloodgrep --version
```

Or build from source with Clang 16+ and **Blood 0.0.22** (exact pin):

```sh
git clone https://github.com/Zozi96/bloodgrep && cd bloodgrep
./build.sh
ln -s "$PWD/bloodgrep" ~/.local/bin/bloodgrep
```

---

## 1. Claude Code

### Option A: Marketplace / Plugin

This repository ships `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.mcp.json`, `hooks/hooks.json`, and `skills/bloodgrep/`.

```sh
claude plugin marketplace add Zozi96/bloodgrep
claude plugin install bloodgrep@bloodgrep
```

### Option B: Standalone Manual Config

1. **MCP server** (`~/.claude.json` or project `.mcp.json`):
   ```sh
   claude mcp add --scope user bloodgrep -- /ABS/PATH/TO/bloodgrep mcp
   ```
   Or JSON:
   ```json
   {
     "mcpServers": {
       "bloodgrep": { "command": "/ABS/PATH/TO/bloodgrep", "args": ["mcp"] }
     }
   }
   ```
2. **Hooks** (merge into `~/.claude/settings.json` or project `.claude/settings.json`):
   Copy the `"hooks"` object from [`hooks/hooks.json`](../../hooks/hooks.json) and replace `bloodgrep` with `'/ABS/PATH/TO/bloodgrep'`.
3. **Skill**: Copy `skills/bloodgrep/` to `~/.claude/skills/bloodgrep/` (or `.claude/skills/bloodgrep/`), or run `npx skills add Zozi96/bloodgrep`.
4. **Rule**: Copy `integrations/antigravity/rules/AGENTS.md` to `~/.claude/rules/bloodgrep.md` (or `.claude/rules/bloodgrep.md`).

**Removal:** Remove the `bloodgrep` entry from `mcpServers`, remove the `bloodgrep hook` handlers from `settings.json`, and delete `skills/bloodgrep/` and `rules/bloodgrep.md` (or run `claude plugin uninstall bloodgrep@bloodgrep`).

---

## 2. Antigravity

Antigravity loads native plugins from `~/.gemini/config/plugins/<name>/` (user scope) or `.agents/plugins/<name>/` (project scope). Native plugins **must** keep `hooks.json` at the plugin root.

1. Copy the self-contained bundle:
   ```sh
   mkdir -p ~/.gemini/config/plugins
   cp -r integrations/antigravity ~/.gemini/config/plugins/bloodgrep
   ```
   (For project scope, copy into `.agents/plugins/bloodgrep`.)
2. Replace `"bloodgrep"` with `"/ABS/PATH/TO/bloodgrep"` in:
   - `~/.gemini/config/plugins/bloodgrep/mcp_config.json`
   - `~/.gemini/config/plugins/bloodgrep/hooks.json`
3. Restart Antigravity (or reload plugins).

**Removal:** Delete `~/.gemini/config/plugins/bloodgrep/` (or `.agents/plugins/bloodgrep/`).

---

## 3. Codex

### Option A: Marketplace / Plugin

This repo includes `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `plugin.json` (Agent Plugins 1.0), `mcp.json`, `.mcp.json`, `hooks/codex-hooks.json`, and `skills/bloodgrep/`.

```sh
codex plugin marketplace add Zozi96/bloodgrep
codex plugin add bloodgrep@bloodgrep
```

### Option B: Standalone Manual Config

1. **MCP server** (add to `~/.codex/config.toml` or project `.codex/config.toml`):
   ```toml
   [mcp_servers.bloodgrep]
   command = "/ABS/PATH/TO/bloodgrep"
   args = ["mcp"]
   ```
   (Or run `codex mcp add bloodgrep -- /ABS/PATH/TO/bloodgrep mcp`.)
2. **Hooks** (merge into `~/.codex/hooks.json` or `.codex/hooks.json`):
   Copy [`hooks/codex-hooks.json`](../../hooks/codex-hooks.json) and replace `bloodgrep` with `'/ABS/PATH/TO/bloodgrep'`.
3. **Skill**: Copy `skills/bloodgrep/` to `~/.codex/skills/bloodgrep/` (or project `.agents/skills/bloodgrep/`).
4. **Rule block**: Append the contents of `integrations/antigravity/rules/AGENTS.md` inside `<!-- bloodgrep:start -->` / `<!-- bloodgrep:end -->` markers in `~/.codex/AGENTS.md` (or project `AGENTS.md`).

**Removal:** Delete `[mcp_servers.bloodgrep]` from `config.toml`, remove `bloodgrep hook` entries from `hooks.json`, delete `skills/bloodgrep/`, and remove the `<!-- bloodgrep:start --> ... <!-- bloodgrep:end -->` block from `AGENTS.md`.

---

## 4. OpenCode

1. **Plugin**: Copy `integrations/opencode/` (`package.json`, `index.js`) to `~/.config/opencode/plugins/bloodgrep/` (or project `.opencode/plugins/bloodgrep/`). In `index.js`, replace `"bloodgrep"` in `const BLOODGREP_BIN = process.env.BLOODGREP_BIN || "bloodgrep";` with your absolute binary path.
2. **Config** (`~/.config/opencode/opencode.json` or `opencode.jsonc`; project `opencode.json`):
   - **V2 schema (default):**
     ```json
     {
       "mcp": {
         "servers": {
           "bloodgrep": {
             "type": "local",
             "command": ["/ABS/PATH/TO/bloodgrep", "mcp"],
             "codemode": false
           }
         }
       },
       "plugins": ["/ABS/HOME/.config/opencode/plugins/bloodgrep"]
     }
     ```
   - **V1 schema (legacy):**
     ```json
     {
       "mcp": {
         "bloodgrep": {
           "type": "local",
           "command": ["/ABS/PATH/TO/bloodgrep", "mcp"],
           "enabled": true
         }
       },
       "plugin": ["/ABS/HOME/.config/opencode/plugins/bloodgrep"]
     }
     ```
3. **Skill**: Copy `skills/bloodgrep/` to `~/.config/opencode/skills/bloodgrep/` (or `.opencode/skills/bloodgrep/`).

**Removal:** Remove `bloodgrep` from `mcp.servers` (or `mcp`) and `plugins` (or `plugin`), and delete `plugins/bloodgrep/` and `skills/bloodgrep/`.

---

## 5. Grok Build (TUI + Desktop App)

### TUI (`~/.grok/` or `$GROK_HOME`, project `.grok/`)

1. **MCP server** (`~/.grok/config.toml`):
   ```toml
   [mcp_servers.bloodgrep]
   command = "/ABS/PATH/TO/bloodgrep"
   args = ["mcp"]
   ```
   (Or `grok mcp add bloodgrep -- /ABS/PATH/TO/bloodgrep mcp`.)
2. **Hooks** (`~/.grok/hooks/bloodgrep.json`):
   ```json
   {
     "hooks": {
       "PreToolUse": [
         {
           "matcher": "Bash|Grep",
           "hooks": [
             { "type": "command", "command": "'/ABS/PATH/TO/bloodgrep' hook pre-tool --agent grok", "timeout": 5 }
           ]
         }
       ],
       "SessionStart": [
         {
           "hooks": [
             { "type": "command", "command": "'/ABS/PATH/TO/bloodgrep' hook session-start --agent grok", "timeout": 10 }
           ]
         }
       ]
     }
   }
   ```
3. **Skill**: Copy `skills/bloodgrep/` to `~/.grok/skills/bloodgrep/`.
4. **Rule**: Copy `integrations/antigravity/rules/AGENTS.md` to `~/.grok/rules/bloodgrep.md`.

### Desktop App / Agents Window (`~/.cursor/`, when installed)

1. Copy `.cursor-plugin/plugin.json`, `.mcp.json`, `hooks/hooks.json`, and `skills/bloodgrep/` into `~/.cursor/plugins/local/bloodgrep/` (replacing `bloodgrep` with the absolute binary path and `--agent grok`).
2. Alternatively, add `bloodgrep` to `~/.cursor/mcp.json` and hooks to `~/.cursor/hooks.json`.
3. For project scope inside a repo using `.cursor/`, add `.cursor/mcp.json` and `.cursor/rules/bloodgrep.mdc`.

> **Deduplication:** Grok also reads Claude Code hooks automatically. When `${GROK_HOME:-$HOME/.grok}/hooks/bloodgrep.json` exists and `GROK_HOOK_EVENT` is set, the Claude hook exits silently so hooks do not fire twice.

**Removal:** Remove `[mcp_servers.bloodgrep]` from `config.toml`, delete `hooks/bloodgrep.json`, `skills/bloodgrep/`, `rules/bloodgrep.md`, and any `~/.cursor/plugins/local/bloodgrep/` / `~/.cursor/mcp.json` / `~/.cursor/hooks.json` entries.

---

## 6. Hermes Agent

Hermes runs the zero-dependency Python plugin across CLI, TUI, and gateway surfaces (avoiding surface gaps of shell hooks).

1. **Plugin**: Copy `integrations/hermes/` (`plugin.yaml`, `__init__.py`) to `$HERMES_HOME/plugins/bloodgrep/` (default `~/.hermes/plugins/bloodgrep/`, project `.hermes/plugins/bloodgrep/`). In `__init__.py`, replace `"bloodgrep"` in `BLOODGREP_BIN = os.environ.get("BLOODGREP_BIN", "bloodgrep")` with your absolute binary path.
2. **Config** (merge into `$HERMES_HOME/config.yaml`):
   ```yaml
   mcp_servers:
     bloodgrep:
       command: "/ABS/PATH/TO/bloodgrep"
       args:
         - "mcp"

   plugins:
     enabled:
       - bloodgrep
   ```
3. **Skill**: Copy `skills/bloodgrep/` to `$HERMES_HOME/skills/bloodgrep/`.
4. **Project rules (optional)**: Add `integrations/antigravity/rules/AGENTS.md` inside `<!-- bloodgrep:start -->` / `<!-- bloodgrep:end -->` markers in the repo's `AGENTS.md`.

**Removal:** Remove `bloodgrep:` under `mcp_servers:` and `- bloodgrep` under `plugins.enabled:` in `config.yaml`, then delete `plugins/bloodgrep/` and `skills/bloodgrep/`.

---

## Verify Any Setup

```sh
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | bloodgrep mcp
bloodgrep doctor
```
