# bloodgrep Agent Integrations

`bloodgrep` integrates natively with **Claude Code**, **Antigravity**, **Codex**, **OpenCode**, **Grok Build** (TUI + Desktop App), and **Hermes Agent**.

## Quick Start

Install the binary and auto-configure every detected agent (user scope):

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
bloodgrep doctor
```

Opt out of automatic agent configuration with `sh -s -- --no-setup` (or `BLOODGREP_NO_SETUP=1`).

Configure specific agents or a single project explicitly:

```sh
bloodgrep setup --agent claude,codex,opencode --dry-run
bloodgrep setup --agent all --scope project --dir /path/to/repo
bloodgrep doctor --scope project --dir /path/to/repo
```

Remove integrations or uninstall everything:

```sh
bloodgrep setup --remove                         # remove recorded user-scope integrations
bloodgrep setup --remove --scope project --dir . # remove project-scope integrations
bloodgrep uninstall --dry-run                    # preview binary + integration cleanup
bloodgrep uninstall                              # remove binary, symlinks, and recorded integrations
bloodgrep uninstall --keep-integrations          # remove only the binary and symlinks
```

## Guides

- **[Agent-Delegated Setup](agent-setup.md)** — Copy-paste prompt to let any coding agent install, configure, and verify `bloodgrep`.
- **[Manual Setup Guide](manual-setup.md)** — Step-by-step manual configuration, marketplace/plugin install commands, and manual removal for all 6 agents.
- **[ADR-0003](../adr/0003-agent-integrations.md)** — Architecture decisions, hook policy, state tracking, and module DAG.

## Capability Matrix

| Agent | MCP (4 tools) | Skill | Rules | `PreToolUse` Redirection | `SessionStart` Warm/Hint | Native Repo Bundle |
|---|---|---|---|---|---|---|
| **Claude Code** | `~/.claude.json` (`.mcp.json`) | `~/.claude/skills/bloodgrep/` | `~/.claude/rules/bloodgrep.md` | `Grep` + `Bash` (`rg`/`grep`/`egrep`/`fgrep`/`git grep`) | Yes | `.claude-plugin/`, `.mcp.json`, `hooks/hooks.json`, `skills/` |
| **Antigravity** | Plugin `mcp_config.json` | Plugin `skills/bloodgrep/` | Plugin `rules/AGENTS.md` | `run_command` + `grep_search` | Yes (`injectSteps`) | `integrations/antigravity/` (root `hooks.json`) |
| **Codex** | `config.toml` `[mcp_servers.bloodgrep]` | `~/.codex/skills/bloodgrep/` (`.agents/skills/`) | Managed block in `AGENTS.md` | `Bash` | Yes | `.codex-plugin/`, `.agents/plugins/marketplace.json`, `hooks/codex-hooks.json`, `plugin.json`, `mcp.json` |
| **OpenCode** | `opencode.json(c)` (auto V2/V1; `codemode: false` in V2) | `skills/bloodgrep/` | Via Skill + MCP `instructions` | `tool.execute.before` (`grep`, `bash`, `shell`) via zero-dep JS plugin | Yes (`session.created`) | `integrations/opencode/` (`package.json`, `index.js`) |
| **Grok Build** (TUI + Desktop) | `~/.grok/config.toml` (+ `~/.cursor/mcp.json` when present) | `~/.grok/skills/bloodgrep/` (+ `.cursor/plugins/local/bloodgrep/`) | `~/.grok/rules/bloodgrep.md` (+ `.cursor/rules/bloodgrep.mdc` in project) | `Bash\|Grep` (with Claude dedup guard) | Warm daemon silently (TUI) | `.cursor-plugin/`, `plugin.json`, `mcp.json`, `hooks/hooks.json` |
| **Hermes Agent** | `$HERMES_HOME/config.yaml` (`mcp_servers.bloodgrep`) | `$HERMES_HOME/skills/bloodgrep/` | Project `AGENTS.md` managed block | `pre_tool_call` (`search_files`, `terminal`) via zero-dep Python plugin | Yes (`on_session_start`) | `integrations/hermes/` (`plugin.yaml`, `__init__.py`) |

## Hook Policy

- **Intelligent redirection (`pre-tool`):** Blocks compatible built-in grep calls and standalone `rg`/`grep`/`egrep`/`fgrep`/`git grep`/`ag`/`ack` shell commands **only** in repositories with a `.bloodgrep/` index or at least 2,000 examinable files, returning the exact equivalent `search_code` MCP call and `bloodgrep search` CLI command.
- **Safe pass-through:** Leaves small unindexed repositories, single-file searches, pipelines, redirections, command substitutions, non-recursive `grep`, unsupported flags (`-g`/`--glob`, `-t`/`--type`, `-A`/`-B`/`-C`, `-U`, `-P`, `-v`, `-o`, etc.), PCRE lookaround/backreferences, Hermes filename-glob mode (`target: "files"`), and malformed JSON completely untouched (fail-open).
- **Non-mutating `session-start`:** Never creates `.bloodgrep/`. Warms the global daemon and injects a short reminder if an index already exists; hints at `bloodgrep index` / `index_repo` when an unindexed repository reaches 2,000+ searchable files.
- **Claude/Grok deduplication:** When Claude Code hooks are invoked inside Grok (`GROK_HOOK_EVENT` set) and `${GROK_HOME:-$HOME/.grok}/hooks/bloodgrep.json` exists, the Claude hook returns an empty allow so hooks never fire twice.
- **100% offline & reversible:** All templates are embedded in the single `bloodgrep` binary. Every file, directory, and shared config entry managed by `bloodgrep setup` is tracked in `${BLOODGREP_STATE_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/bloodgrep}/integrations.json` so `bloodgrep setup --remove` and `bloodgrep uninstall` cleanly undo only what bloodgrep added.
