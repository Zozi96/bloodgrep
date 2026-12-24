---
description: "Every bloodgrep command and flag: index, search, status, drop, daemon, setup, doctor, hook, mcp, uninstall, with defaults and exit codes."
sidebar_position: 3
---

# Commands

```text
bloodgrep index <repo> [--rebuild] [--no-daemon]
    build or incrementally update the index
bloodgrep search <pattern> <repo> [options]
    search (indexed, via daemon by default)
bloodgrep status <repo>
    index state + pending changes + daemon status
bloodgrep drop <repo>
    detach from daemon and delete the index
bloodgrep daemon start [--cache-mb N] | stop | status
bloodgrep setup [--agent LIST|all] [--scope user|project]
                [--dir PATH] [--dry-run] [--remove]
bloodgrep doctor [--agent LIST|all] [--scope user|project] [--dir PATH]
bloodgrep hook <pre-tool|session-start> [--agent NAME]
bloodgrep mcp [--timeout 30]
    MCP server on stdio (4 tools)
bloodgrep uninstall [--keep-integrations] [--dry-run] [--yes]
```

## Search options

| Flag | Meaning |
|---|---|
| `-i`, `--ignore-case` | Case-insensitive (Unicode-aware, also with `-F`) |
| `-F`, `--fixed-strings` | Literal string instead of regex |
| `-w`, `--word-regexp` | Whole-word matches |
| `--budget N` | Token budget over rendered output (alias `--max-tokens`) |
| `--max-per-file N` | Cap matches shown per file |
| `--max-files N` | Cap files shown |
| `--max-line-chars N` | Truncate long lines |
| `--json` | Stable JSON output |
| `--files-only` | File paths with counts and an omitted-matches notice |
| `-l`, `--files-with-matches` | Plain path per line, early exit |
| `--scan` | Force a plain parallel scan |
| `--index` | Use the index even below the 2,000-file threshold |
| `--no-daemon` | Read `base.bgi` + `delta.bgi` directly, no daemon |
| `--fresh` | Force a parallel walk+stat freshness check |
| `--hidden`, `--no-ignore`, `--include-noise` | Broaden scope beyond index defaults (declares a scan) |
| `--` | End of options: the next argument is the pattern, even if it starts with `-` |

Patterns that start with a dash work two ways:
`bloodgrep search -- '-foo' <repo>` or `bloodgrep search '[-]foo' <repo>`.

Defaults: `--budget 2000`, `--max-per-file 5`, `--max-files 30`,
`--max-line-chars 180`; `0` means unlimited for each. Passing `--scan`
together with `--index` is a usage error (exit 2), and so is a missing
search path: a nonexistent root is never silently treated as an empty
result.

Exit codes: search `0` = matches found, `1` = no matches, `2` = error.
Other commands: `0` = ok, `1` = failed / nothing to report, `2` = usage error.

Daemon and installer environment variables:

| Variable | Meaning | Default |
|---|---|---|
| `BLOODGREP_RUNTIME_DIR` | Daemon runtime directory override | OS cache/runtime dir |
| `BLOODGREP_CACHE_MB` | Daemon cache cap (MiB) | `256` |
| `BLOODGREP_REPO_IDLE_S` | Detach a repo after this idle time (s) | `1800` |
| `BLOODGREP_DAEMON_IDLE_S` | Daemon exits after this idle time (s) | `900` |
| `BLOODGREP_STATE_DIR` | Integration state directory | OS state dir |
| `BLOODGREP_NO_SETUP` | Installer: skip agent auto-setup when `1` | unset |

## Output rules worth knowing

- Text output that leaves something out says how much in its last line.
- In text mode, control characters other than tabs render as `\u{a}`, and a
  file name that looks like an output line gets a `./` prefix, so neither
  names nor matched lines can forge output. `--json` carries both exactly.
- Regex and `-F` share one engine, so `-i` and `-w` follow Unicode in both
  (`-F -i año` finds `AÑO`).
