---
description: "The spoor MCP server: search_code, index_repo, index_status, drop_index, host config, and timeout behavior."
sidebar_position: 6
---

# MCP server

`spoor mcp` runs a Model Context Protocol server on stdio with four
annotated tools:

| Tool | Annotations | Purpose |
|---|---|---|
| `search_code` | read-only, idempotent | Full CLI parity: pattern, path, and every search flag (`files_only`, `files_with_matches`, `max_per_file`, `max_files`, `max_line_chars`, `hidden`, `no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`) |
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
`json`.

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
