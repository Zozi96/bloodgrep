---
name: spoor
description: Search code with spoor, an indexed code search for agents that keeps results within a token budget (`spoor` CLI and `search_code` MCP tool). Use it whenever you are about to grep a codebase and `spoor` is installed, a `search_code` tool is available or the repo has a `.spoor/` folder. Also use it when a spoor search finds nothing, leaves matches out, refuses a pattern or says it is scanning, and when someone wants to install, uninstall, or index with spoor or connect its MCP server.
license: MIT
---

# spoor

spoor finds the lines that match a pattern and shows as many as fit a token budget, the most useful first in `search_code` and `--json`. Every match is checked against the files as they are now, so results are never stale. The index only makes searches faster; it does not change what they find.

## Pick the interface

- **MCP tools**, when available (pass `path` as an absolute path: the default is the server's working directory, which may not be your project):
  - `search_code` — full parity with `spoor search` (including `files_only`, `files_with_matches`, `max_per_file`, `max_files`, `max_line_chars`, `hidden`, `no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`, `budget`, and `json`), plus `cursor`, `order`, `overview`, `also`, `modified_since`, `changed_this_session`, `seen` and `session`.
  - `find_symbol` — where a plain name is defined (`name`, case-sensitive) or every definition in one file (`outline: true` with a file `path`), computed at query time with 0 index bytes (`"schema":"spoor.symbols/v1"` with `json: true`).
  - `find_references` — classified references (`mode: "refs"`), approximate callers grouped by enclosing function (`mode: "callers"`), or approximate callees inside matching definitions (`mode: "callees"`), with ambiguity disclosed (`"schema":"spoor.refs/v1"` with `json: true`).
  - `explore` — understand a symbol before editing it in one budgeted call (default 1,000 tokens / 4,000 bytes): definitions, callable callees, approximate callers, and key references (`"schema":"spoor.explore/v1"` with `json: true`).
  - `index_repo` — build or refresh `<repo>/.spoor/` and notify the daemon.
  - `index_status` — inspect index health, pending changes, and daemon status.
  - `drop_index` — detach from the daemon and delete `<repo>/.spoor/`.
- **`spoor` CLI** otherwise, or when running directly in the shell.
- **Neither**: installing runs a script from the internet or builds from source, so ask the user first, then follow [references/setup.md](references/setup.md). Until then use your usual search tool.

If a `PreToolUse` hook redirects a built-in grep or shell `rg`/`grep`/`git grep` call in an indexed or large repository, run the exact `search_code` call or `spoor search` command suggested in the hook message. On indexed repos, `SessionStart` may include a compact `hot map` (< 250 tokens), and editing a widely referenced Tier 1 definition (15+ files) emits an advisory allow note suggesting `explore` before changing its signature.

To connect or verify integrations across Claude Code, Antigravity, Codex, OpenCode, Grok Build, and Hermes Agent (`spoor setup`, `spoor doctor`), or to uninstall spoor (`spoor uninstall`), follow [references/setup.md](references/setup.md).

## Search

```sh
spoor search 'fn \w+_handler' <path>              # regex
spoor search -F 'main(' <path>                    # literal text
spoor search parse_config <path> --files-only     # each file with its number of matching lines
spoor def QuerySet <path>                         # where a name is defined (0 index bytes)
spoor def --outline <file>                        # all definitions in one file, in order
spoor refs parse_datetime <path>                  # classified references, grouped by scope
spoor callers parse_datetime <path>               # approximate callers by name (ambiguity noted)
spoor callees parse_datetime <path>               # approximate body callees (ambiguity noted)
spoor explore QuerySet <path>                     # defs + callers + callees + refs (1,000 tok default)
```

`-i` ignores case, `-w` matches whole words, `--json` gives a stable, versioned format (`"schema":"spoor.search/v1"`) in which every match has an `id` such as `src/a.rs#L42`. `<path>` is one folder or one file. There is no glob or file-type filter, so narrow by naming a subfolder. `spoor def` accepts `--json` (`"schema":"spoor.symbols/v1"`), `--budget`, `--max-per-file`, `--max-files`, `--max-line-chars`, `--cursor`, `--overview`/`--no-overview`, and the same index/filter flags; Tier 2 languages are labeled low confidence, and prose/data yield none. `spoor refs`, `spoor callers`, and `spoor callees` accept `--json` (`"schema":"spoor.refs/v1"`), `--budget`, `--max-per-file`, `--max-files`, `--max-line-chars`, and the same index/filter flags; results match by name without type resolution and always state how many definitions exist.

Patterns are close to ripgrep's, with these differences from what you may expect:

- Alternation is `a|b`. The grep spelling `a\|b` looks for a literal `|` and quietly finds nothing.
- A match stays within one line.
- Lookbehind, backreferences and nearly all lookahead are refused. Search for the simpler pattern and filter the results yourself.
- A pattern that starts with `-` is taken for an option; put `--` before the pattern to stop option parsing, with any options (such as `-F` or `--files-only`) before the `--`: `spoor search -- --dry-run <path>`. There is no `-e` option. In regex mode (not `-F`), the bracket form also works: `'[-]-dry-run'`. (The `search_code` MCP tool does not parse CLI options, so it needs neither.)
- Options take their value after a space. `--budget=4000` is refused.

## Read the result before you conclude

| You see | It means | Next |
|---|---|---|
| `... (+N omitted matches across M files; ...)`, or `"truncated":true` | You have part of the matches | See "When matches are left out" |
| `next cursor: ...`, or `"next":"..."` | There is another page | Pass it as `cursor`, see below |
| `rollup: ...`, or `"rollup"` | Most matching files are left out; these are counts by folder, extension and top files | Open the group you want with its cursor |
| `(+N identical)`, or `"repeats":N` | N other lines read the same; they come later | Nothing |
| `0 examined` | No file was searched, usually because the path is wrong | Fix the path, then search again |
| Files examined, `0 matched` | Nothing in the files searched. A note, or `"diagnostics"`, counts the files that were skipped and why | See "Before you say it does not exist" |
| `did you mean: ...`, or `"suggestions"` | These spellings do match, as often as it says, in the files searched | Search again with the one you meant |
| `the index is behind the files ...`, or `"index":"stale"` | The search can have missed new or changed files | Repeat it with `--fresh` |
| `scanning (...)`, or `note: read every file, ...` | Slower, but just as complete | Nothing, or see "Index" if you will search a lot |
| `[in context: path:40-41, unchanged]`, or `"in_context"` | You were sent these lines earlier in this session, and they are proven unchanged | Use what you have. If you no longer have it, repeat with `seen: "full"` |
| `changed since it was sent`, or `"changed_since_sent"` | The file is not what you saw before | Go by the new lines; read the file again before you edit it |
| `(shown for query N)`, or `"shown_elsewhere"` | Another query of the same call shows this line | Look there |
| Exit code 2, or `pattern refused` | The search did not run. This is not "no matches", which is exit code 1 | Fix the pattern or option |

### When matches are left out

`search_code` and `--json` rank what they show: definitions first, then other code, then docs and tests, then vendored or generated files. So the first page usually answers "where is this defined?". For more, repeat the same call with the cursor you were given:

```sh
spoor search parse_config <path> --json --cursor <cursor>
```

Keep the pattern, path and options the same, or the cursor is refused; only the budget, `max_files` and `json` may change. A cursor from a rollup shows just that folder, extension or file. Plain CLI text lists files by path without cursors; `--order ranked` gives it both, and `--overview` a rollup.

Three separate caps apply: 30 files (`--max-files`), 5 lines per file (`--max-per-file`) and 2000 tokens (`--budget`). The notice only mentions the token budget (`--max-tokens` is the same option), but raising it does nothing when another cap did the cutting.

To find an example or a definition, make the pattern or the path more specific. When the task needs every occurrence, such as a rename or "who calls this?", get the complete list of files and work through it:

```sh
spoor search old_name <path> --files-only --budget 0 --max-files 0
```

`0` lifts a cap. Counts such as `(12 matches)` are matching lines and are exact even when lines are left out. A result is complete when there is no omitted notice. The MCP `search_code` tool supports the same caps (`budget`, `max_files`, `max_per_file`, `max_line_chars`, `files_only`, `files_with_matches`).

### Ask for several things, or only for what is new

- **Several searches in one call** share one budget and do not repeat each other's lines: `also: [{"pattern": "..."}]` in MCP, `--also PATTERN` on the CLI, up to 10 in all.
- **Recent work:** `modified_since: "2h"` (`--modified-since 2h`) or `changed_this_session: true` (`--changed-this-session`) search only files that changed. `order: "recent"` (`--order recent`) puts them first.
- **A search you repeat:** in `search_code`, lines you were already sent come back as references, which leaves more room for new ones. `seen: "delta"` only counts them, `seen: "full"` sends everything again.
- **In a subagent,** pass a `session` name of its own with every call, or `seen: "full"`. Otherwise you can get references to lines that only another agent was sent.

On the CLI, nothing is held back unless you pass `--json --session NAME`.

### Before you say it does not exist

These are skipped by default (in normal text output, the `scope:` line shows which filters were on; `--files-only` omits those flags):

- files ignored by `.gitignore` (`--no-ignore` searches them)
- files and folders whose name starts with a dot, such as `.github/` and `.env` (`--hidden`)
- noise: lockfiles, minified and generated code, `node_modules/`, `target/`, `dist/`, `bin/` and similar (`--include-noise`)
- binary files, always

A search that finds nothing counts what it skipped for each of these reasons (`"skipped"` in JSON; a file can count for several), files of the repo outside `<path>` (`outside_path`), and files it could not read. No count for a reason means that nothing was skipped for it, so there is no need to search again with that option. The exception is `"partial":true` (in text, `time ran out`): then counts can be too low or missing.

Otherwise, repeat the search with all three options before you report that something is not in the repo (in MCP `search_code`, pass `no_ignore: true`, `hidden: true`, and `include_noise: true`). You can also pass a hidden or noise folder directly as `path`, such as `/repo/.github` or `/repo/bin` (a folder matched by a parent `.gitignore` can still be skipped). Name the folder rather than a file in it: a single noise file is still skipped, and shows as `0 examined`.

## Index

An index pays off from about 2,000 searchable files. Below that, a repo with no index is scanned, which is already fast there; an existing index is used at any size.

```sh
spoor index <repo>       # build it, or bring it up to date
spoor status <repo>      # what it holds and what changed since
spoor drop <repo>        # delete it
```

- **Index the repo root, not its subfolders.** A search of a subfolder uses the parent repo's index, scoped to that subfolder, so one root index serves the whole tree. Build a separate index only for a folder you search as a standalone root.
- **Once is enough.** In the default daemon mode, files you edit or add later are picked up at search time. With `--no-daemon`, a search reads the index as it is on disk, so pass `--fresh` to catch files added since the index was built. Index again when spoor says the index cannot be used, for instance after the repo was moved or spoor was upgraded.
- **The pattern decides whether the index helps.** Every alternative needs at least 3 literal characters in a row: `parse_config|load_config` uses the index, `parse_config|[0-9]+` reads every file.
- **It writes `<repo>/.spoor/`.** That is a cache, so make sure `.spoor/` is in the repo's `.gitignore`.
