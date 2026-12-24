---
name: bloodgrep
description: Search code with bloodgrep, an indexed code search for agents that keeps results within a token budget (`bloodgrep` CLI and `search_code` MCP tool). Use it whenever you are about to grep a codebase and `bloodgrep` is installed, a `search_code` tool is available or the repo has a `.bloodgrep/` folder. Also use it when a bloodgrep search finds nothing, leaves matches out, refuses a pattern or says it is scanning, and when someone wants to install, uninstall, or index with bloodgrep or connect its MCP server.
license: MIT
---

# bloodgrep

bloodgrep finds the lines that match a pattern and shows as many as fit a token budget. Every match is checked against the files as they are now, so results are never stale. The index only makes searches faster; it does not change what they find.

## Pick the interface

- **MCP tools**, when available (pass `path` as an absolute path: the default is the server's working directory, which may not be your project):
  - `search_code` — full parity with `bloodgrep search` (including `files_only`, `files_with_matches`, `max_per_file`, `max_files`, `max_line_chars`, `hidden`, `no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`, `budget`, and `json`).
  - `index_repo` — build or refresh `<repo>/.bloodgrep/` and notify the daemon.
  - `index_status` — inspect index health, pending changes, and daemon status.
  - `drop_index` — detach from the daemon and delete `<repo>/.bloodgrep/`.
- **`bloodgrep` CLI** otherwise, or when running directly in the shell.
- **Neither**: installing runs a script from the internet or builds from source, so ask the user first, then follow [references/setup.md](references/setup.md). Until then use your usual search tool.

If a `PreToolUse` hook redirects a built-in grep or shell `rg`/`grep`/`git grep` call in an indexed or large repository, run the exact `search_code` call or `bloodgrep search` command suggested in the hook message.

To connect or verify integrations across Claude Code, Antigravity, Codex, OpenCode, Grok Build, and Hermes Agent (`bloodgrep setup`, `bloodgrep doctor`), or to uninstall bloodgrep (`bloodgrep uninstall`), follow [references/setup.md](references/setup.md).

## Search

```sh
bloodgrep search 'fn \w+_handler' <path>              # regex
bloodgrep search -F 'main(' <path>                    # literal text
bloodgrep search parse_config <path> --files-only     # each file with its number of matching lines
```

`-i` ignores case, `-w` matches whole words, `--json` gives a stable format. `<path>` is one folder or one file. There is no glob or file-type filter, so narrow by naming a subfolder.

Patterns are close to ripgrep's, with these differences from what you may expect:

- Alternation is `a|b`. The grep spelling `a\|b` looks for a literal `|` and quietly finds nothing.
- A match stays within one line.
- Lookbehind, backreferences and nearly all lookahead are refused. Search for the simpler pattern and filter the results yourself.
- A pattern that starts with `-` is taken for an option, and there is no `--` or `-e` to prevent it. In regex mode (not `-F`), put the dash in brackets: `'[-]-dry-run'` (or use the `search_code` MCP tool, which does not parse CLI options).
- Options take their value after a space. `--budget=4000` is refused.

## Read the result before you conclude

| You see | It means | Next |
|---|---|---|
| `... (+N omitted matches across M files; ...)`, or `"truncated":true` | You have part of the matches | See "When matches are left out" |
| `0 examined` | No file was searched, usually because the path is wrong | Fix the path, then search again |
| Files examined, `0 matched` | Nothing in the files searched, and some files are skipped | See "Before you say it does not exist" |
| `scanning (...)`, or `note: read every file, ...` | Slower, but just as complete | Nothing, or see "Index" if you will search a lot |
| Exit code 2, or `pattern refused` | The search did not run. This is not "no matches", which is exit code 1 | Fix the pattern or option |

### When matches are left out

Three separate caps apply: 30 files (`--max-files`), 5 lines per file (`--max-per-file`) and 2000 tokens (`--budget`). The notice only mentions the token budget (`--max-tokens` is the same option), but raising it does nothing when another cap did the cutting.

To find an example or a definition, make the pattern or the path more specific. When the task needs every occurrence, such as a rename or "who calls this?", get the complete list of files and work through it:

```sh
bloodgrep search old_name <path> --files-only --budget 0 --max-files 0
```

`0` lifts a cap. Counts such as `(12 matches)` are matching lines and are exact even when lines are left out. A result is complete when there is no omitted notice. The MCP `search_code` tool supports the same caps (`budget`, `max_files`, `max_per_file`, `max_line_chars`, `files_only`, `files_with_matches`).

### Before you say it does not exist

These are skipped by default (in normal text output, the `scope:` line shows which filters were on; `--files-only` omits those flags):

- files ignored by `.gitignore` (`--no-ignore` searches them)
- files and folders whose name starts with a dot, such as `.github/` and `.env` (`--hidden`)
- noise: lockfiles, minified and generated code, `node_modules/`, `target/`, `dist/`, `bin/` and similar (`--include-noise`)
- binary files, always

Repeat the search with all three options before you report that something is not in the repo (in MCP `search_code`, pass `no_ignore: true`, `hidden: true`, and `include_noise: true`). You can also pass a hidden or noise folder directly as `path`, such as `/repo/.github` or `/repo/bin` (a folder matched by a parent `.gitignore` can still be skipped). Name the folder rather than a file in it: a single noise file is still skipped, and shows as `0 examined`.

## Index

An index pays off from about 2,000 searchable files. Smaller repos are always scanned, which is already fast there.

```sh
bloodgrep index <repo>       # build it, or bring it up to date
bloodgrep status <repo>      # what it holds and what changed since
bloodgrep drop <repo>        # delete it
```

- **Index the repo root, not its subfolders.** An index only serves searches of the folder it was built for. Searching a subfolder of an indexed repo therefore scans it, which is fine up to a few thousand files. For a larger one, search the root with a specific pattern.
- **Once is enough.** Files you edit or add later are read at search time. Index again when bloodgrep says the index cannot be used, for instance after the repo was moved or bloodgrep was upgraded.
- **The pattern decides whether the index helps.** Every alternative needs at least 3 literal characters in a row: `parse_config|load_config` uses the index, `parse_config|[0-9]+` reads every file.
- **It writes `<repo>/.bloodgrep/`.** That is a cache, so make sure `.bloodgrep/` is in the repo's `.gitignore`.
