---
description: "Native bloodgrep integrations for Claude Code, Antigravity, Codex, OpenCode, Grok Build, and Hermes: setup, doctor, remove, and hook policy."
sidebar_position: 6
---

# Integrations

One binary wires bloodgrep into six coding agents, fully offline:

| Agent | What gets installed |
|---|---|
| **Claude Code** | MCP entry in `~/.claude.json`, hooks in `~/.claude/settings.json`, skill, rule file |
| **Antigravity** | Self-contained plugin under `~/.gemini/config/plugins/bloodgrep/` (manifest, hooks, skill, rules) |
| **Codex** | `[mcp_servers.bloodgrep]` in `config.toml`, `hooks.json`, skill, managed `AGENTS.md` block |
| **OpenCode** | Plugin + MCP entry; auto-detects V2 (`mcp.servers`) vs V1 (`mcp`) config shapes, handles `opencode.jsonc` |
| **Grok Build** | TUI config under `~/.grok/`, plus the Cursor-based desktop app under `~/.cursor/` when present |
| **Hermes Agent** | Zero-dependency Python plugin, `mcp_servers.bloodgrep` + `plugins.enabled` in `config.yaml`, skill |

```sh
bloodgrep setup                                   # every detected agent, user scope
bloodgrep setup --agent claude,opencode           # a subset
bloodgrep setup --scope project                   # into the current project instead
bloodgrep setup --dry-run                         # show every file that would change
bloodgrep doctor                                  # audit all installed integrations
bloodgrep setup --remove                          # undo exactly what setup recorded
```

## Safety properties

- **Non-destructive edits**: JSON/JSONC, TOML, YAML, and Markdown configs
  are merged, not replaced. A config that cannot be read or decoded is
  never overwritten: setup fails that agent and leaves the file untouched.
- **Idempotent**: running setup twice produces the same files.
- **Tracked**: every created file and modified config is recorded in
  `integrations.json`, so `--remove` and `bloodgrep uninstall` undo only
  bloodgrep's own changes.
- **Hooks fail open**: the pre-tool hook redirects compatible built-in
  grep calls and standalone `rg`/`grep` shell searches to the index only
  when an index exists or the repo has 2,000+ files. Pipelines,
  single-file searches, unsupported flags, and malformed input pass
  through untouched.

## What the hooks do

| Event | Behavior |
|---|---|
| Pre-tool (`PreToolUse` / equivalents) | Redirects compatible built-in grep calls (`Grep`, `grep_search`, `search_files`) and standalone shell searches (`rg`, `grep`, `egrep`, `fgrep`, `git grep`, `ag`, `ack`) to bloodgrep, only when an index exists or the repo has 2,000+ examinable files |
| Session start | Warms the daemon when an index exists; suggests `bloodgrep index` on large unindexed repos; never mutates the repository |

Repo-side plugin and marketplace manifests for all six ecosystems also
ship in the repository itself, if you prefer installing from a checkout:

```sh
claude plugin marketplace add Zozi96/bloodgrep && claude plugin install bloodgrep@bloodgrep
codex plugin marketplace add Zozi96/bloodgrep && codex plugin add bloodgrep@bloodgrep
npx skills add Zozi96/bloodgrep
```

Further reading in the repo:
[capability matrix](https://github.com/Zozi96/bloodgrep/blob/main/docs/integrations/README.md),
[agent-delegated setup](https://github.com/Zozi96/bloodgrep/blob/main/docs/integrations/agent-setup.md),
[manual setup](https://github.com/Zozi96/bloodgrep/blob/main/docs/integrations/manual-setup.md),
[ADR-0003](https://github.com/Zozi96/bloodgrep/blob/main/docs/adr/0003-agent-integrations.md).
