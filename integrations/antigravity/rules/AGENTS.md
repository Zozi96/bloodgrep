# spoor

In indexed or 500+ file repositories:
- Start symbol, definition, caller, callee, call-path, and blast-radius/impact questions with `graph` (`explore`, `def`, `callers`, `callees`, `call_path`, `impact`; accepts `Name` or `Type.method`).
- Prefer `search_code` (batching related queries via `also`) and `find_files` over `Grep`/`Glob`/`rg`/`find`.
- Batch independent calls in parallel. Use `Read` for full files/large sections; reserve `read_code` for surgical symbol, outline, or window reads in very large files (not sequential tiny slices).
- Pass absolute `path` to MCP tools; keep default **Index** and **Budget** (`hidden: true` only for dotfiles; `no_ignore`/`include_noise` only when diagnostics report skipped files you need).
- If a hook redirects a search, run the command it returns. Fan-out and **Dangling Reference** notes are advice only.
