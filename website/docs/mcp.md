---
description: "The spoor MCP server: search_code, find_files, read_code, graph, workspace_changes, edit_code, index_manage, host config, and timeout behavior."
sidebar_position: 6
---

# MCP server

`spoor mcp` runs a Model Context Protocol server on stdio with seven
annotated tools:

| Tool | Annotations | Purpose |
|---|---|---|
| `search_code` | read-only, idempotent | Regex, literal, boolean and proximity search, with every search flag of the CLI |
| `find_files` | read-only, idempotent | File names, paths, globs and types, straight from daemon memory (`spoor.files/v1` with `json: true`) |
| `read_code` | read-only, idempotent | One definition, a line window or an outline of a file, with content hashes (`spoor.read/v1`) |
| `graph` | read-only, idempotent | Symbols and the code graph, by `mode`: `explore`, `def`, `refs`, `callers`, `callees`, `impact`, `call_path`, `file_deps`, `dead_code`, `arch_map` |
| `workspace_changes` | read-only, idempotent | What changed, by `mode`: `files`, `symbols`, or `dangling` references to what was deleted, renamed or removed (`spoor.changes/v1`) |
| `edit_code` | destructive | Rename, replace, edit or insert (`op`); edits of several files are a dry-run diff first |
| `index_manage` | destructive, idempotent | The index, by `action`: `status`, `build` or `drop` (60 s minimum timeout) |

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
`max_line_chars`, `files_only`, `files_with_matches`, `globs`, `types`,
`types_not`, `before_context`, `after_context`, `context`, `multiline`,
`must`, `must_not`, `near_lines`, `expr`, `hidden`, `no_ignore`,
`include_noise`, `scan`, `index`, `no_daemon`, `fresh`, `json`, `schema`
(`v2` by default), `cursor`, `order`, `overview`, `also`, `modified_since`,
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

<SessionMemoryFigure />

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
referenced in 15+ other files adds a note that points to `graph`. It
neither blocks nor approves the edit. An agent that loses its context without
telling should pass `seen: "full"`.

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
