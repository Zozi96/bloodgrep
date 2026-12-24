# spoor

Prefer `spoor` (`search_code`, `find_files`, `read_code` MCP tools or `spoor search` / `spoor files` / `spoor read`) over built-in `Grep`/`Glob` or shell `rg`/`grep`/`git grep`/`find`/`fd` in indexed repositories (user-cache `~/.cache/spoor/` or `<repo>/.spoor/`) or unindexed repositories with 500+ searchable files.

- Always pass `path` as an absolute directory or file path to MCP tools.
- `search_code` / `spoor search` supports `-g`/`--glob`, `-t`/`--type`, `-T`/`--type-not`, `-A`/`-B`/`-C` budgeted context, `-U`/`--multiline`, indexed `--hidden`, and boolean/proximity queries; MCP `json: true` defaults to compact `spoor.search/v2` (`schema: "v1"` opt-in).
- Use `find_files` / `spoor files` for zero-walk ranked file discovery and `read_code` / `spoor read` for Surgical Reads with content hashes.
- Before claiming a symbol or string does not exist, re-run with `hidden: true`, `no_ignore: true`, and `include_noise: true` (CLI: `--hidden --no-ignore --include-noise`).
- Use `index_status` / `spoor status` to inspect index state, `index_repo` / `spoor index` at the repository root to build or refresh an index (`SessionStart` never auto-indexes silently), and `drop_index` / `spoor drop` to delete an index.
- If a hook redirects a grep/glob/`find`/`fd` call, follow the exact MCP call or CLI command it returns. Pre-edit fan-out and **Dangling Reference** warnings (on file deletions or removed/renamed Definitions) are strictly advisory and never block edits.
