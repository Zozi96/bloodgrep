---
description: "Native spoor integrations for Claude Code, Antigravity, Codex, OpenCode, Grok Build, and Hermes: setup, doctor, remove, and hook policy."
sidebar_position: 7
---

# Integrations

One binary wires spoor into six coding agents, fully offline:

| Agent | What gets installed |
|---|---|
| **Claude Code** | MCP entry in `~/.claude.json`, hooks in `~/.claude/settings.json`, skill, rule file |
| **Antigravity** | Self-contained plugin under `~/.gemini/config/plugins/spoor/` (manifest, hooks, skill, rules) |
| **Codex** | `[mcp_servers.spoor]` in `config.toml`, `hooks.json`, skill, managed `AGENTS.md` block |
| **OpenCode** | Plugin + MCP entry; auto-detects V2 (`mcp.servers`) vs V1 (`mcp`) config shapes, handles `opencode.jsonc` |
| **Grok Build** | TUI config under `~/.grok/`, plus the Cursor-based desktop app under `~/.cursor/` when present |
| **Hermes Agent** | Zero-dependency Python plugin, `mcp_servers.spoor` + `plugins.enabled` in `config.yaml`, skill |

```sh
spoor setup                                   # every detected agent, user scope
spoor setup --agent claude,opencode           # a subset
spoor setup --scope project                   # into the current project instead
spoor setup --dry-run                         # show every file that would change
spoor setup --agent claude --allow-tools      # also allow the read-only tools in Claude Code
spoor doctor                                  # audit all installed integrations
spoor setup --remove                          # undo exactly what setup recorded
```

## Safety properties

- **Non-destructive edits**: JSON/JSONC, TOML, YAML, and Markdown configs
  are merged, not replaced. A config that cannot be read or decoded is
  never overwritten: setup fails that agent and leaves the file untouched.
- **Idempotent**: running setup twice produces the same files.
- **Tracked**: every created file and modified config is recorded in
  `integrations.json`, so `--remove` and `spoor uninstall` undo only
  spoor's own changes.
- **Hooks fail open**: whatever the hook does not recognize, or cannot
  replace with an equivalent search, runs untouched.
- **Hooks do not decide**: a note about an edit or a delete never
  approves it. Your agent asks for permission as it would without spoor.

## What the hooks do

<HookFigure />

| Event | Behavior |
|---|---|
| Before a search | In a repo with an index, or with 500+ examinable files, sends the agent's own search tools and standalone `rg`, `grep`, `egrep`, `fgrep`, `git grep`, `ag`, `ack`, `find` and `fd` commands to spoor, when spoor finds what they would find |
| Before an edit or a delete | Adds a note when the definition is used in 15+ files, or when something still refers to what goes away |
| Session start | Warms the daemon when an index exists; suggests `spoor index` on large unindexed repos; never mutates the repository |

Pipelines, single-file searches, flags or patterns without an
equivalent, and searches of ignored or generated folders run as they are.

## Steps that only you can take

- **Claude Code** asks before each spoor call until a rule allows it, and
  until then the hook leaves searches with `Grep`. To allow the five tools
  that only read, run `spoor setup --agent claude --allow-tools`.
  `Read(...)` deny rules do not apply to MCP tools, so spoor could then
  read a file that such a rule protects. With `--scope project`, Claude Code
  applies project `permissions.allow` only after you trust the workspace
  (for headless `claude -p`, pass `--allowedTools` or use user scope).
- **Codex** skips new hooks until you approve them in `/hooks`.
- **Hermes Agent** loads plugins from a project only with
  `HERMES_ENABLE_PROJECT_PLUGINS=1`.

Repo-side plugin and marketplace manifests for all six ecosystems also
ship in the repository itself, if you prefer installing from a checkout:

```sh
claude plugin marketplace add Zozi96/spoor && claude plugin install spoor@spoor
codex plugin marketplace add Zozi96/spoor && codex plugin add spoor@spoor
npx skills add Zozi96/spoor
```

In Claude Code and Codex, use the plugin or `spoor setup`, not both.

Further reading in the repo:
[capability matrix](https://github.com/Zozi96/spoor/blob/main/docs/integrations/README.md),
[agent-delegated setup](https://github.com/Zozi96/spoor/blob/main/docs/integrations/agent-setup.md),
[manual setup](https://github.com/Zozi96/spoor/blob/main/docs/integrations/manual-setup.md),
[ADR-0003](https://github.com/Zozi96/spoor/blob/main/docs/adr/0003-agent-integrations.md),
[ADR-0007](https://github.com/Zozi96/spoor/blob/main/docs/adr/0007-hooks-that-do-not-decide.md).
