---
description: "The spoor MCP server: search_code, find_symbol, find_references, explore, index_repo, index_status, drop_index, host config, and timeout behavior."
sidebar_position: 6
---

# MCP server

`spoor mcp` runs a Model Context Protocol server on stdio with seven
annotated tools:

| Tool | Annotations | Purpose |
|---|---|---|
| `search_code` | read-only, idempotent | Full CLI parity: pattern, path, and every search flag (`files_only`, `files_with_matches`, `max_per_file`, `max_files`, `max_line_chars`, `hidden`, `no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`) |
| `find_symbol` | read-only, idempotent | Where a plain name is defined at query time (0 index bytes), or `outline: true` with a file `path` to list all definitions in order (`spoor.symbols/v1` with `json: true`) |
| `find_references` | read-only, idempotent | Classified references (`mode: "refs"`), approximate callers (`"callers"`), or approximate callees (`"callees"`) by name with ambiguity disclosed (`spoor.refs/v1` with `json: true`) |
| `explore` | read-only, idempotent | One-call symbol exploration (default 1,000 tokens / 4,000 B): definitions, callable callees, approximate callers, and key references (`spoor.explore/v1` with `json: true`) |
| `index_repo` | read-write, idempotent | Build or update `<repo>/.spoor/` and notify the daemon (60 s minimum timeout) |
| `index_status` | read-only | Index state, pending changes, daemon attachment |
| `drop_index` | destructive, idempotent | Detach from the daemon and delete `<repo>/.spoor/` |

The `initialize` response carries `instructions` that steer hosts to prefer
`search_code` with absolute paths on indexed or large repositories, and to
broaden filters before declaring a symbol absent. When a search cannot use
the index, the response gains a second text block explaining why, so the
agent does not mistake a scoped result for a global absence.

Point any MCP host at the binary:

```json
{ "mcpServers": { "spoor": { "command": "spoor", "args": ["mcp"] } } }
```

`search_code` takes the full parameter set: `pattern`, `path`, `fixed`,
`ignore_case`, `word`, `budget`, `max_per_file`, `max_files`,
`max_line_chars`, `files_only`, `files_with_matches`, `hidden`,
`no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`,
`json`, `cursor`, `order`, `overview`, `also`, `modified_since`,
`changed_this_session`, `seen`, `session`.

Results are ranked: definitions first, then other code, docs, tests, and
vendored files. When a page ends before the result does, its last line has
the cursor to the next one; repeat the call with it as `cursor`. When most
of many files are left out, a rollup counts the matches by folder,
extension and top files, each with a cursor of its own.

A search that finds nothing says how many files it skipped and why
(ignore rules, hidden, noise, binary, outside the path), whether the index
is behind the files, and which similar names do match and how often. With
`json`, these are `diagnostics` and `suggestions`.

## Session memory

The daemon remembers which lines each session was sent. Lines that are
proven unchanged come back as references, such as
`[in context: src/auth.rs:40-41, unchanged]`, and leave room for new ones.
Files that changed since then are flagged and their lines sent again.
Without proof, for instance after a daemon restart, everything is sent.

- `seen`: `refs` (default), `delta` (known lines are only counted) or
  `full` (send everything again). `SPOOR_SEEN` in the server's environment
  sets the default; `full` turns this off.
- `session`: by default, each server process is one session. Subagents that
  share a server should each pass a name of their own, or `seen: "full"`.

When a host compacts or clears a conversation, spoor's `SessionStart`
hook forgets that matching `session_id` (via `SPOOR_SESSION` when set),
falling back to that repository's seats when anonymous, or all sessions
if unindexed. In indexed repos with 20+ files, `SessionStart` also emits
a compact `hot map` (< 250 tokens), and editing a Tier 1 definition
referenced in 15+ other files emits an advisory (non-blocking) note
suggesting `explore`. An agent that loses its context without telling
should pass `seen: "full"`.

## Timeout protection

The server supervises a killable `mcp-worker` subprocess. Cheap linear
queries delegate to the daemon for RAM-speed execution; expensive PikeVM
patterns are nominated by the daemon and verified locally in the worker,
so the timeout can abort them cleanly without taking the server down.
A search that runs longer than **10 seconds** (default) is stopped and
returned as a tool error without results; raise it for very large repos.
`spoor search` on the CLI has no timeout.

```sh
spoor mcp --timeout 30
# or per host config: "args": ["mcp", "--timeout", "30"]
```

Most users never run this directly: `spoor setup` registers the server
with each detected agent. See [Integrations](./integrations.md).
