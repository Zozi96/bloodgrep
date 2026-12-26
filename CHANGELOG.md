# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Slimmed MCP `tools/list` schemas, `initialize.instructions`, and `RULE_MD`, removing rarely used internal/debug flags from the advertised tool schemas while keeping full runtime compatibility in `spoor mcp`: `tools/list` dropped from 10,433 B (~2,608 tok) to 6,819 B (~1,704 tok; compact envelope 6,345 B), `initialize.instructions` from 637 B (~159 tok) to 324 B (~81 tok), and `RULE_MD` from 2,173 B (~543 tok) to 584 B (~146 tok) — total always-loaded overhead dropped from 13,243 B (~3,310 tok) to 7,727 B (~1,931 tok, −41.7%).
- Updated `initialize.instructions`, `RULE_MD`, and `skills/spoor/SKILL.md` so agents keep the default **Index** and **Budget** active on their first search instead of passing `no_ignore` / `include_noise` preemptively (both force a full **Scan**).
- Updated `initialize.instructions`, `SessionStart`, `RULE_MD`, and MCP `graph`/`read_code` descriptions to guide agents to start symbol/caller/callee/call-path/impact questions with `graph`, batch independent calls in parallel, use `Read` for full files/large sections, and reserve `read_code` for surgical reads in very large files.

### Added

- Windows x64 (**beta**) support on Blood `0.0.23`: restored blocking CI (`.github/workflows/windows.yml`), added `windows-x86_64-beta` zip packaging and checksum verification to `.github/workflows/release.yml`, and documented PowerShell installation and beta limits ([#39](https://github.com/Zozi96/spoor/issues/39)).
- Qualified symbol lookup (`Type.method` and `mod::fn`) in `def`, `refs`, `callers`, and `callees` (matching `graph`'s `explore`, `impact`, and `call_path` modes) without changing the daemon RPC protocol.

### Fixed

- Fixed Windows path-separator and root handling across parent-index discovery (`find_index_root`), parallel directory walking (`ancestor_rel_base`, `join_fs_path`, `trim_root_slash`, `parent_dir_str`), daemon `OP_READ_FILE` containment checks (`is_inside_root`), `apply_refresh` / `event_rel`, hook/edit/search path helpers, and `spoor uninstall` (`\` separators, `spoor.exe` discovery, and resolved separator matching), plus Windows test-suite compatibility (JSON-escaped paths, symlink capability probe, POSIX-only guards).
- Excluded dotfiles and agent configuration paths (such as `.mcp.json` and `.claude/...`) from the `recent:` list in the `SessionStart` hot map.
- `spoor setup --agent claude --scope project --allow-tools` and `spoor doctor --agent claude --scope project` now remind users that project-scoped `permissions.allow` applies only after Claude Code trusts the workspace, and that headless `claude -p` needs `--allowedTools` or user scope.

## [0.3.2] - 2026-12-26

### Changed

- `spoor changes --mode dangling` reads the files itself instead of asking the daemon for them one at a time. On Django, looking for `mark_safe` (263 results) took 74 ms instead of 2.0 s.
- `spoor def`, `refs`, `callers`, `callees`, and `explore` execute in parallel inside the daemon against cached file bytes (`OP_DEFINE` / `OP_REFS`) instead of fetching candidate files one RPC at a time, keeping **Session** memory and live freshness intact ([#30](https://github.com/Zozi96/spoor/issues/30)). On Django 6.0 (warm median of 15 runs), `def QuerySet .` dropped from 315.4 ms (v0.3.1) to 16.0 ms (23.3 ms `--no-daemon`), `def mark_safe .` from 81.0 ms to 12.2 ms (13.7 ms `--no-daemon`), `refs QuerySet .` from 134.6 ms to 28.3 ms (31.6 ms `--no-daemon`), and `explore QuerySet .` from 126.9 ms to 25.4 ms (27.9 ms `--no-daemon`), with identical output.

### Fixed

- `spoor changes --mode dangling` and `workspace_changes` find what still uses a renamed or removed **Definition** without being given its name ([#25](https://github.com/Zozi96/spoor/issues/25)). Before, they only knew of deleted files. Names that are still defined somewhere else, or as common as `get`, are left out, and the note says so. `--deleted` and `--removed-def` still answer only what they are asked.
- What a file defined before it changed is kept when the **Index** is built again, so `--mode symbols` and `--mode dangling` no longer forget earlier changes.
- `spoor changes --mode dangling` indexes deleted filenames and removed **Definitions** instead of checking every line against every deleted file name, parses imports structurally to skip qualified imports naming another module (such as `from django.db import models`), and reports each matching line once even when multiple deleted files share a basename ([#31](https://github.com/Zozi96/spoor/issues/31)). On Django 6.0, deleting `django/contrib/gis/geos` + `django/contrib/gis/db` dropped from 38.73 s / 4,190 lines (v0.3.1) to 1.30 s / 1,047 lines, and deleting all of `django/contrib/gis` dropped from 158.25 s / 1,587,284 lines to 1.86 s / 3,385 lines.

## [0.3.1] - 2026-12-26

### Changed

- spoor is built with Blood **0.0.23** (was 0.0.22). Building from source needs that version, and Blood now keeps its build cache in `~/.cache/blood` instead of `.blood/` in the repository. Results and the **Index** format are the same, so no rebuild is needed.

### Fixed

- `spoor --help` lists `spoor index --local` and `spoor setup --allow-tools`.

## [0.3.0] - 2026-12-25

Design and measurements: [ADR-0006](docs/adr/0006-v03-architecture-and-roadmap.md) and [BENCHMARKS.md](BENCHMARKS.md).

### Added

- **Wave 1 — `#1` scan engine, file discovery, filters, Surgical Read, and compact JSON `v2`:**
  - Default **Index** storage moved to the platform user cache (`~/.cache/spoor/indexes/<repo-hash>/` on Linux, configurable via `SPOOR_CACHE_DIR` / `XDG_CACHE_HOME`), with `--local` opt-in for `<repo>/.spoor/` and automatic detection of existing `<repo>/.spoor/`.
  - Upgraded binary **Index** format from `BGIDX001` to **`BGIDX002`** (`BGDEL002` overlay) with `--hidden` coverage metadata and daemon-served `mtime_ns`; older `BGIDX001` indexes rebuild cleanly with an explicit notice.
  - Parallel walk+search pipeline (`--scan`), parallel `spoor status`, hoisted AVX2/Teddy multi-literal SIMD prefiltering (`std.simd.u8x32`), zero-extra-`stat` daemon ranking, and daemon `GlobalCache` RAM reads for symbols and reads.
  - Zero-walk filename/path finder (`spoor files` / MCP `find_files`, `spoor.files/v1`) served from daemon RAM (`path_to_id`) with parallel walk fallback.
  - **Surgical Read** (`spoor read` / MCP `read_code`, `spoor.read/v1`) for **Definition** bodies, `<path>#L<line>` ±N windows, enclosing **Definitions**, and file outlines with FNV-1a `content_hash` and **Session** memory deduplication.
  - Pure-Blood path filters (`-g`/`--glob`, `-t`/`--type`, `-T`/`--type-not` with 30 canonical types and aliases), **Budget**-bounded context lines (`-A`/`-B`/`-C` with honest match counts), multiline search (`-U`/`--multiline`), and boolean/proximity **Query** expressions (`--and`, `--not`, `--near`, `--expr`).
  - Compact JSON contract **`spoor.search/v2`** as the MCP and `--json` default (grouping matches per file with `l`/`t`, dropping redundant `<path>#L<line>` `id` handles, trimming default small-needle metadata), while preserving `spoor.search/v1` via `--schema v1` / MCP `schema: "v1"`.
  - Unified **Session** memory (`Memory`) across `search_code`, `read_code`, and `graph`.
- **Wave 2 — Live workspace changes, deletions, and upgraded 6-agent hooks:**
  - Daemon **Journal** now records **added, modified, and deleted** paths alongside symbol signature snapshots.
  - **Session** memory emits `deleted_since_sent` notifications alongside `changed_since_sent` across `search_code` and `read_code`.
  - Added `spoor changes` / MCP `workspace_changes` (`spoor.changes/v1`) supporting `files` (added/modified/deleted) and `dangling` (**Dangling References** to deleted files or removed/renamed **Definitions**, skipping comments and strings).
  - Upgraded all 6 native agent hooks (Claude Code, Antigravity, Codex, OpenCode, Grok Build, Hermes Agent): lowered unindexed activation threshold from 2,000 to **500** examinable files (indexed repos stay active at any size), added `Glob`/`find`/`fd` → `find_files` redirection, captured `Grep`/`rg` calls with `-g`/`-t`/`-A/-B/-C`/`-U`, added strictly advisory deletion and signature **Dangling Reference** warnings, and kept `SessionStart` strictly non-mutating (zero silent auto-indexing).
- **Wave 3 — Persistent zero-token Code Graph (`BGGPH001`) and 15 Tier-1 languages:**
  - Promoted **Java** to Tier 1 alongside the 14 existing Tier-1 languages (Python, Go, Rust, Ruby, PHP, JS/TS, Kotlin, Swift, Blood, PowerShell, Shell, C#, C, C++ — **15 Tier-1 languages** total plus Tier 2 generic coverage).
  - Single-pass binary **Code Graph** sidecar (`BGGPH001` `graph.bgi` + `BGGDL001` `graph_delta.bgi`, bound to `base.header_hash`), extracted alongside `base.bgi` with **0 LLM tokens** and zero external AST/LSP dependencies, maintained live by `GraphOverlay`.
  - Explicit **Edge Confidence** tags (`import_resolved`, `scope_resolved`, `name_match`) on every edge.
  - Deterministic graph CLI subcommands and MCP `graph` modes (`spoor.graph/v1`): `explore --graph`, `impact` (N-hop and `--changed`), `path` (`call_path` BFS), `deps` (`importers`, `dependencies`, iterative Tarjan SCC `cycles`), `dead` (`dead_code` with dynamic-dispatch/entrypoint caveats), `arch` (**Architecture Map** PageRank hubs + communities), and `changes --mode symbols`.
- **Wave 4 — Structured Edits, 7-tool MCP consolidation, and 4-axis benchmark suite:**
  - **Structured Edits** (`edit_code` / `spoor rename|replace|edit`) with tiered safety: multi-file `rename_symbol` and `batch_replace` default to `dry_run=true` (**Edit Plan** unified diff) and require confirmation + optimistic `Ident` + atomic multi-file rollback; single-file `edit_symbol` and `insert_after_symbol` require `expected_hash`; all applied edits refresh `delta.bgi`, `graph_delta.bgi`, `GlobalCache`, and `Memory` synchronously and emit post-edit **Dangling Reference** checks. *(Final integration note: benchmarked post-merge via `bench/bench_v03.py` — see "v0.3.0 benchmarks (post-merge verification, 2026-12-24)" in [BENCHMARKS.md](BENCHMARKS.md): 15/15 MCP eval tasks passed, 7 tools, −51.3% schema overhead; one post-merge defect found by the corpus benchmarks, tracked in issue #12.)*
  - Consolidated MCP server surface back to **7 polymorphic tools** (`search_code`, `find_files`, `read_code`, `graph`, `workspace_changes`, `edit_code`, `index_manage`) while keeping granular CLI subcommands and `v1` schema compatibility.
  - Added deterministic, zero-LLM-token 4-axis benchmark suite [`bench/bench_v03.py`](bench/bench_v03.py) covering search/scan/`find_files`/JSON `v2` vs `v1`, **Code Graph** build/footprint/latency + 7-mutation incremental consistency, **Structured Edits** & deletion safety, and a 15-task MCP eval with `tools/list` schema token accounting.

_Also included in `0.3.0` (carried forward from pre-release `[Unreleased]`):_

- Tier-1 symbol support for **PowerShell** (`.ps1`/`.psm1`/`.psd1` were not
  mapped at all before): `function`/`filter`/`workflow` definitions including
  scope prefixes (`script:`, `global:`, …) and `Verb-Noun` names, plus `class`
  and `enum` types. Comments (`#` and `<# #>`) and here-strings are handled.
- Tier-1 symbol support for **Shell**: functions defined as `name() {`,
  `function name {` or `function name() {`, including a brace on the following
  line (previously missed entirely).
- Tier-1 symbol support for **C#**: classes, structs, interfaces, enums and
  records with any modifier run, plus methods and constructors attributed to
  their containing type.
- Tier-1 symbol support for **C** and **C++** (one shared C-family scanner):
  structs/unions/enums with bodies, typedefs (including anonymous and
  function-pointer ones) and functions with the brace on the same or the next
  line; C++ adds namespaces, templates, out-of-line methods, `using` aliases
  and export macros between keyword and name (`class LLVM_ABI Module`).

- **`spoor setup --agent claude --allow-tools`** allows the five read-only MCP tools in Claude Code; `--remove` takes the rules away. `Read(...)` deny rules do not apply to MCP tools, so it is opt-in.
- **`spoor hook --agent cursor`** and `hooks/cursor-hooks.json`, in the hook format of the Grok Build desktop app.
- `spoor setup` and `spoor doctor` print the steps that only you can take (allow rules in Claude Code, `/hooks` in Codex, project plugins in Hermes) and notice when the spoor plugin is enabled, so that nothing is installed twice.

### Changed

- **Cold index build 3–22× faster than 0.3.0 (#13)**, with byte-identical indexes: Laravel 1,880 → 86 ms, Django 2,250 → 126 ms, synth51k 1,010 → 300 ms. Edges are resolved on numbered names, on all cores and alongside the shard encoding; a file numbers its names and a worker its files, so that each mention of one takes 4 bytes at most; an open file is asked if it is unchanged instead of its path; `base.bgi` is written while the graph is still being resolved. Against 0.2.0, which has no **Code Graph** and leaves out hidden files, all three are within the +15% guardrail: Laravel +13%, Django −26%, synth51k −32%.
- **`search -l` on broad queries through the daemon (#14):** the paths of an answer are built with less work per file, 4–6% faster over 51,006 files. Interleaved against 0.2.0, queries that return 2,300 files or more are 2–7% faster.

- Definition names may contain an internal hyphen, so `spoor def Append-Path`
  and `refs` work for PowerShell and Shell commands. In those two languages
  the hyphen joins name parts (`Path` does not match inside `Append-Path`);
  in code, member access and variables still end a hyphenated name.

### Fixed

- **Capped indexed `search -l` stops reading soon after its page is full (#18):** plain `-l` with a file cap stops reading soon after its page is full, making broad queries much faster and keeping the daemon cache small.
- **Redirected searches find what the original would:** `grep 'a\|b'` and other basic patterns are translated, dotfiles are included when the original reads them, and the message says when ignored or generated files are left out. Searches without an equivalent run as they are: ignored or generated folders, `find` and `fd` calls that also list folders, `find -path`, `rg --replace`, and several commands on separate lines.
- **Claude Code:** a search is redirected only once spoor may run without asking. Before, `grep`, which needs no approval, became a call that did. Setup and doctor follow `CLAUDE_CONFIG_DIR`.
- **Codex:** the plugin's hooks and MCP server load, and `apply_patch` edits are read from the key Codex sends.
- **OpenCode:** the plugin works in V1, which refused it, and in V2, where it registered no hooks. It is now one file, `plugins/spoor.js`, that needs no config entry. Setup removes the old folder and entry.
- **Hermes Agent:** a redirect blocks the call (`message`, not `reason`), notes reach the model through the tool's result, and the plugin reads `TERMINAL_CWD` and `file_glob`.
- **Grok Build:** `run_terminal_command` and `search_replace` are recognized, and the desktop app gets hooks in its own format, once.
- **File types** match ripgrep's more closely (`js` includes `.vue`, `shell` includes `.bashrc`, `java` includes `.properties`, and others).
- Documentation that still named the four MCP tools of 0.2.0 or the 2,000-file threshold, and the default `--json` schema on the CLI (`v1`).
- **Index crash on C#, C++ and PowerShell corpora (#12):** a type name not followed by `<` sent the generics scanner below zero (`integer_overflow` in `past_angles_in`). Aspnetcore, PowerShell, Blood, Linux and LLVM now index. A `typedef` whose body is longer than 20 KB no longer hangs the build.
- **A root spelled in another letter case finds its index on macOS and Windows:** the user cache keyed its folder on the resolved root's exact spelling, so a root indexed as `sub` was not found as `SUB`. Where the filesystem folds case, the cache folder is now keyed on the folded root, so every spelling of one root shares its index.
- **Benchmark harnesses against v0.3.0 (#15):** `bench/bench_v020.py` measures the index wherever the binary keeps it (`<repo>/.spoor/` or the user cache), fails if there is none, gives each binary its own corpus copy, cache and daemon, and labels results with the versions measured. `bench/agent_eval.py` asks its questions through the consolidated `graph` tool (6/6), or through the older tools on older binaries.

### Security

- **Hook notes no longer approve the call they are about:** a **Dangling Reference** or fan-out note answered `permissionDecision: "allow"`, which made Claude Code run that `rm` or edit without its permission prompt. Notes now carry no decision in any agent ([ADR-0007](docs/adr/0007-hooks-that-do-not-decide.md)).

## [0.2.0] - 2026-12-24

Design and measurements: [ADR-0005](docs/adr/0005-agent-output-contract-and-ranking.md) and [BENCHMARKS.md](BENCHMARKS.md).

### Added

- **Versioned JSON contract `spoor.search/v1`:** every match has a stable `id` (`<path>#L<line>`), and whatever a page leaves out is counted.
- **Ranked results:** definitions first, then other code, then tests, with vendored and generated files last. The order is the same through the daemon, `--no-daemon` and `--scan`. Choose it with `--order ranked|walk|recent`.
- **Stateless cursors:** `--cursor` continues a ranked result, and the page says so if files changed in between.
- **Rollups:** match counts by folder, extension and top files when a page leaves out most of a broad result. Groups come with a cursor that opens just that group. Control them with `--overview` / `--no-overview`.
- **Zero-result diagnostics:** an empty search reports the files it skipped (ignored, hidden, noise, binary, unreadable, outside the path) and the state of the index.
- **Near-miss suggestions:** up to 5 names that differ in case, word style or a typo, each looked up and given with its real match and file counts.
- **Batches:** `--also PATTERN` (MCP `also`) runs up to 10 searches in one call with one shared token budget and one deadline (`--timeout` on the CLI). Lines already shown by an earlier query are only referred to.
- **Working-set filters:** `--modified-since` and `--changed-this-session` limit a search to recently changed files and count what they leave out.
- **Telemetry:** `freshness` and `usage` in JSON report the index state, tokens, search and explanation time, and files ruled out by the index. `--stats` prints the cost on stderr for plain text, and `spoor status` shows the index generation.
- **Session memory:** the daemon remembers which lines an MCP session was sent and returns those proven unchanged as references, spending the saved budget on new lines. Anything not proven unchanged is sent again. Control it with `seen` (`refs`, `delta`, `full`), `session`, `SPOOR_SEEN` and `SPOOR_SESSION`; the CLI takes part only with `--json` and a named session.
- **Definitions at query time:** `spoor def NAME`, `spoor def --outline FILE` and the MCP tool `find_symbol`, with the JSON contract `spoor.symbols/v1`. Matches from generic language patterns are marked low confidence.
- **References, callers and callees:** `spoor refs`, `spoor callers`, `spoor callees` and the MCP tool `find_references`, with the JSON contract `spoor.refs/v1`. Matching is by name, without type resolution, and every result discloses how many definitions share the name.
- **Symbol exploration:** `spoor explore NAME` and the MCP tool `explore` combine definitions, callees, callers and key references in one call with a default budget of 1,000 tokens (`spoor.explore/v1`).
- **Hot map at session start:** in indexed repos, the `SessionStart` hook adds a summary of the main folders, file types and recently modified files, in under 250 tokens.
- **Pre-edit fan-out warning:** the `PreToolUse` hook warns when an edit changes the signature of a production definition that is referenced in 15 or more other files. It is advisory and never blocks the edit.
- **Session reset from hooks:** when an agent compacts or clears its context, the `SessionStart` hook makes the daemon forget what that session was sent, falling back to the repo and then to all sessions.

### Changed

- `--json` and MCP `search_code` now return ranked pages by default. Plain CLI text on stdout keeps its previous order and format unless `--order`, `--cursor` or `--overview` asks for pages.
- With `--json --files-only`, `matches` is now empty; it used to hold lines that the option promises to leave out.
- Plain `-l` output has a faster path.

### Fixed

- The bundled agent skill now gives `--` as the way to search for a pattern with a leading dash, and no longer makes outdated claims about subfolder searches, index freshness and the 2,000-file threshold.

## [0.1.0] - 2026-12-24

First release under the name **spoor**. The tool was formerly released as bloodgrep; versioning restarts here, and the bloodgrep-era releases and tags were removed. See [ADR-0004](docs/adr/0004-rename-to-spoor.md).

### Added

- Automatic index migration: on first use, an existing `<repo>/.bloodgrep/` is renamed to `<repo>/.spoor/` in place. The index format is unchanged, so no rebuild is needed.

### Changed

- **Breaking:** renamed bloodgrep to spoor everywhere: repository, binary and CLI, Blood package, MCP server, plugins, skills, hooks, agent integrations and docs site. Old GitHub URLs redirect.
- **Breaking:** environment variables `BLOODGREP_*` are now `SPOOR_*`, with no aliases.
- **Breaking:** the daemon runtime directory and recorded integration state are not migrated. Run `spoor setup` once after upgrading, and `spoor doctor` to verify.

### Fixed

- Subdirectory searches support `--fresh` together with `--no-daemon`.
- Daemon hardened against denial-of-service inputs, and the Hermes integration flow YAML corrected. (Both from the final pre-rename pull request, as listed in the GitHub release notes.)

[Unreleased]: https://github.com/Zozi96/spoor/compare/v0.3.2...HEAD
[0.3.2]: https://github.com/Zozi96/spoor/compare/v0.3.1...v0.3.2
[0.3.1]: https://github.com/Zozi96/spoor/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/Zozi96/spoor/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/Zozi96/spoor/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Zozi96/spoor/releases/tag/v0.1.0
