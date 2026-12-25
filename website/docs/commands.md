---
description: "Every spoor command and flag: index, search, status, drop, daemon, setup, doctor, hook, mcp, uninstall, with defaults and exit codes."
sidebar_position: 4
---

# Commands

```text
spoor index <repo> [--rebuild] [--no-daemon]
    build or incrementally update the index
spoor search <pattern> <repo> [options]
    search (indexed, via daemon by default)
spoor def <name> [path] [options] | --outline <file>
    where a name is defined, or what one file defines (computed at query time)
spoor refs|callers|callees <name> [path] [options]
    classified references and approximate callers/callees by name (ambiguity noted)
spoor explore <name> [path] [options]
    definitions, callers, callees, and key references in one budgeted call (1,000 tok default)
spoor status <repo>
    index state + pending changes + daemon status
spoor drop <repo>
    detach from daemon and delete the index
spoor daemon start [--cache-mb N] | stop | status
spoor setup [--agent LIST|all] [--scope user|project]
                [--dir PATH] [--allow-tools] [--dry-run] [--remove]
spoor doctor [--agent LIST|all] [--scope user|project] [--dir PATH]
spoor hook <pre-tool|session-start> [--agent NAME]
    search redirect, notes on edits and deletes, scoped compact forget, and <250-token hot map
spoor mcp [--timeout 30]
    MCP server on stdio (7 tools)
spoor uninstall [--keep-integrations] [--dry-run] [--yes]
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
| `--json` | Versioned JSON output (`spoor.search/v1`), best matches first |
| `--order ranked\|walk\|recent` | Best matches first, by path, or newest files first (default: `ranked` for `--json` and MCP, `walk` for text) |
| `--cursor TOKEN` | Continue a ranked result, or open one group of its rollup; repeat the same pattern, path and options |
| `--overview`, `--no-overview` | Always or never add counts by folder, extension and top files |
| `--also PATTERN` | One more search in the same call and budget, up to 10 in all |
| `--timeout S` | Time limit for a call with `--also` |
| `--modified-since AGE\|TIME` | Only files changed since then, such as `2h` |
| `--changed-this-session` | Only files changed since the daemon began to watch the repo |
| `--session NAME` | With `--json`: do not repeat lines that `NAME` was already sent and that are proven unchanged |
| `--seen refs\|delta\|full` | Name those lines, only count them, or send them again (default: `refs`) |
| `--stats` | What the response cost, on stderr |
| `--files-only` | File paths with counts and an omitted-matches notice |
| `-l`, `--files-with-matches` | Plain path per line, early exit |
| `--scan` | Force a plain parallel scan |
| `--index` | Use the index even below the 500-file threshold |
| `--no-daemon` | Read `base.bgi` + `delta.bgi` directly, no daemon |
| `--fresh` | Force a parallel walk+stat freshness check |
| `--hidden` | Also search hidden files and folders (the index covers them) |
| `--no-ignore`, `--include-noise` | Broaden scope beyond the index (declares a scan) |
| `--` | End of options: the next argument is the pattern, even if it starts with `-` |

Patterns that start with a dash work two ways:
`spoor search -- '-foo' <repo>` or `spoor search '[-]foo' <repo>`.

## Defaults

<Numbers
  items={[
    {value: '2,000', label: 'tokens', note: <code>--budget</code>},
    {value: '5', label: 'matches per file', note: <code>--max-per-file</code>},
    {value: '30', label: 'files', note: <code>--max-files</code>},
    {value: '180', label: 'characters per line', note: <code>--max-line-chars</code>},
  ]}
/>

`0` means unlimited for each. Passing `--scan`
together with `--index` is a usage error (exit 2), and so is a missing
search path: a nonexistent root is never silently treated as an empty
result.

When nothing matches, notes on stderr (with `--json`, the keys `diagnostics`
and `suggestions`) say how many files were skipped and why, and which
similar names do match.

## Exit codes

| Code | Search | Other commands |
|---|---|---|
| `0` | Matches found | Ok |
| `1` | No matches | Failed, or nothing to report |
| `2` | Error | Usage error |

## Environment variables

| Variable | Meaning | Default |
|---|---|---|
| `SPOOR_RUNTIME_DIR` | Daemon runtime directory override | OS cache/runtime dir |
| `SPOOR_CACHE_MB` | Daemon cache cap (MiB) | `256` |
| `SPOOR_REPO_IDLE_S` | Detach a repo after this idle time (s) | `1800` |
| `SPOOR_DAEMON_IDLE_S` | Daemon exits after this idle time (s) | `900` |
| `SPOOR_SESSION` | Name of the MCP server's session; on the CLI, used only with `--seen` | random per MCP server |
| `SPOOR_SEEN` | MCP: default for `seen` (`refs`, `delta` or `full`) | `refs` |
| `SPOOR_STATE_DIR` | Integration state directory | OS state dir |
| `SPOOR_NO_SETUP` | Installer: skip agent auto-setup when `1` | unset |

## Output rules worth knowing

- Text output that leaves something out says how much in its last line.
- In text mode, control characters other than tabs render as `\u{a}`, and a
  file name that looks like an output line gets a `./` prefix, so neither
  names nor matched lines can forge output. `--json` carries both exactly.
- Regex and `-F` share one engine, so `-i` and `-w` follow Unicode in both
  (`-F -i año` finds `AÑO`).
