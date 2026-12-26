# spoor

Prefer `spoor` MCP tools (`search_code`, `find_files`, `read_code`, `graph`, `workspace_changes`, `edit_code`, `index_manage`) or the `spoor` CLI over `Grep`/`Glob`/`rg`/`find` in indexed or 500+ file repositories.

- Pass `path` as an absolute path to MCP tools; keep the default **Index** and **Budget** active (use `hidden: true` only for dotfiles such as `.github/`, and `no_ignore`/`include_noise` only when diagnostics report skipped files you need).
- If a hook redirects a search, run the command it returns. Fan-out and **Dangling Reference** notes are advice only.
