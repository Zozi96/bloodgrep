---
description: "Every spoor command and flag: search, files, read, symbols, the code graph, edits, index, daemon, setup and MCP, with defaults and exit codes."
sidebar_position: 4
---

# Commands

A `[path]` left out means the current folder. `spoor --help` prints the full
list of options for each command.

## Index

```text
spoor index [path] [--rebuild] [--no-daemon] [--local]
    build or update the index and the code graph
spoor status [path]
    index state, pending changes and daemon status
spoor drop [path]
    detach from the daemon and delete the index
```

The index goes to your user cache, not to the repository. With `--local` it
goes to `<repo>/.spoor/`, and spoor keeps using that folder while it exists.

## Search and read

```text
spoor search <pattern> [path] [options]
    search file contents, through the index if there is one
spoor files [query] [path] [-g GLOB] [-t TYPE] [-T TYPE]
            [--hidden] [--json]
    find files by name, path or glob
spoor read <file[#Lline|:start-end]>
           [--symbol NAME | --enclosing | --outline] [-C N] [--json]
    one definition, some lines or an outline, with a hash of what was read
spoor changes [path] [--mode files|symbols|dangling] [--since MS]
              [--deleted FILE] [--removed-def NAME] [--json]
    what changed under the daemon's watch, and what broke with it
```

`changes --mode dangling` needs no names. It looks for uses of every file that
was deleted and every definition that was renamed or removed since the daemon
began to watch the repository. The note at the end of the answer says which
names it left out, because they are still defined somewhere else or are as
common as `get`. It goes by name and not by type, so read the lines before you
change them. Pass one with `--removed-def` to look for it anyway. With
`--deleted` or `--removed-def` the answer covers what you name.

## Symbols and the code graph

```text
spoor def <name> [path] | --outline <file>
    where a name is defined, or what one file defines
spoor refs|callers|callees <name> [path]
    classified references, and approximate callers and callees by name
spoor explore <name> [path] [--graph]
    definitions, callers, callees and key references in one call
spoor impact <target|--changed> [path] [--hops N]
    what a change to a file or a symbol can reach
spoor path <from> <to> [path] [--max-depth N]
    the shortest chain of calls between two symbols
spoor deps [file] [path] [--mode importers|dependencies|cycles|all]
    who imports a file, what it imports, and import cycles
spoor dead [path] [--scope PREFIX]
    definitions that nothing refers to
spoor arch [path] [--top N]
    the central symbols and groups of modules
```

The commands from `impact` to `arch`, and `explore --graph`, need an index.

## Edits

```text
spoor rename <old> <new> [path] [-g GLOB] [-t TYPE]
             [--include-strings] [--include-comments] [--apply]
spoor replace <pattern> <replacement> [path]
              [-F] [-g GLOB] [-t TYPE] [--apply]
spoor edit <file> <symbol> --expected-hash H
           --body CODE | --body-file FILE [--insert-after] [--dry-run]
```

`rename` and `replace` show a diff and write nothing until you pass `--apply`.
`edit` writes at once, but only if the hash that `spoor read` gave you still
matches the file.

## Daemon, agents and MCP

```text
spoor daemon start [--cache-mb N] | stop | status
spoor setup [--agent LIST|all] [--scope user|project]
            [--dir PATH] [--allow-tools] [--dry-run] [--remove]
spoor doctor [--agent LIST|all] [--scope user|project] [--dir PATH]
spoor hook <pre-tool|session-start> [--agent NAME]
    what your agent runs; you do not need to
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
| `-U`, `--multiline` | A match can span several lines |
| `-g`, `--glob GLOB` | Only paths that match, or not with a leading `!`; repeatable |
| `-t`, `--type TYPE` / `-T`, `--type-not TYPE` | Only files of a language, or all but those; repeatable |
| `-A N`, `-B N`, `-C N` | Lines of context after, before, or on both sides, within the budget |
| `--and TERM`, `--not TERM`, `--near N` | Terms that must also appear, must not, or must be within N lines |
| `--expr EXPR` | The same as one expression, such as `A AND B NOT C` or `A NEAR/3 B` |
| `--budget N` | Token budget over rendered output (alias `--max-tokens`) |
| `--max-per-file N` | Cap matches shown per file |
| `--max-files N` | Cap files shown |
| `--max-line-chars N` | Truncate long lines |
| `--json` | Versioned JSON output, best matches first |
| `--schema v1\|v2` | The JSON format: `v1` (default here) or the compact `v2` (default in MCP) |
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
| `--index` | Expect an index: without one, the notice asks for `spoor index` even in a small repo |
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

| Command | `0` | `1` |
|---|---|---|
| `search`, `files`, `read`, `def`, `refs`, `callers`, `callees`, `explore` | Found | Nothing found |
| `impact`, `path`, `deps`, `dead`, `arch`, `changes --mode symbols` | Answered, even if the answer is empty | The code graph could not be queried |
| `changes --mode dangling` | Something refers to what is gone | Nothing does |
| `changes --mode files` | Listed | Nothing changed, and the record is incomplete |
| `rename`, `replace`, `edit` | Done, or shown as a diff | Refused or failed |
| `status`, `daemon status` | Usable index, daemon running | No index, no daemon |
| Everything else | Ok | Failed or cancelled |

`2` always means an error in how the command was called, a refused pattern or
a missing folder.

## Environment variables

| Variable | Meaning | Default |
|---|---|---|
| `SPOOR_CACHE_DIR` | Where indexes are kept | `~/.cache/spoor/indexes` on Linux, `~/Library/Caches/spoor/indexes` on macOS |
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
