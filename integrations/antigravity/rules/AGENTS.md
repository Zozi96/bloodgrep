# bloodgrep

Prefer `bloodgrep` (`search_code` MCP tool or `bloodgrep search`) over built-in grep or shell `rg`/`grep`/`git grep` in repositories with a `.bloodgrep/` index or 2,000+ searchable files.

- Always pass `path` as an absolute directory or file path to MCP tools.
- Before claiming a symbol or string does not exist, re-run with `hidden: true`, `no_ignore: true`, and `include_noise: true` (CLI: `--hidden --no-ignore --include-noise`).
- Use `index_status` / `bloodgrep status` to inspect index state, `index_repo` / `bloodgrep index` at the repository root to speed up repeated searches, and `drop_index` / `bloodgrep drop` to delete an index.
- If a hook redirects a grep call, follow the exact `search_code` call or `bloodgrep search` command it returns.
