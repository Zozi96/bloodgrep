# spoor

Prefer `spoor` (`search_code` MCP tool or `spoor search`) over built-in grep or shell `rg`/`grep`/`git grep` in repositories with a `.spoor/` index or 2,000+ searchable files.

- Always pass `path` as an absolute directory or file path to MCP tools.
- Before claiming a symbol or string does not exist, re-run with `hidden: true`, `no_ignore: true`, and `include_noise: true` (CLI: `--hidden --no-ignore --include-noise`).
- Use `index_status` / `spoor status` to inspect index state, `index_repo` / `spoor index` at the repository root to speed up repeated searches, and `drop_index` / `spoor drop` to delete an index.
- If a hook redirects a grep call, follow the exact `search_code` call or `spoor search` command it returns.
