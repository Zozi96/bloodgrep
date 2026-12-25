<a href="https://zozi96.github.io/spoor/">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg">
  <img src="docs/assets/hero-light.svg" alt="spoor: code search your agent can afford. A trail of paw prints crosses a field of 2,502 files straight to the two that match." width="100%">
</picture>
</a>

<div align="center">

**Indexed code search, a zero-token Code Graph and safe Structured Edits for coding agents.**<br>
One binary, written in [Blood](https://github.com/anomalyco/blood).

<p>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/version-0.3.0-dc1f3a?style=flat-square&labelColor=1a1717" alt="version 0.3.0"></a>
  <a href="#mcp"><img src="https://img.shields.io/badge/MCP-7%20tools-dc1f3a?style=flat-square&labelColor=1a1717" alt="7 MCP tools"></a>
  <a href="#agent-integrations"><img src="https://img.shields.io/badge/agents-6%20native-dc1f3a?style=flat-square&labelColor=1a1717" alt="6 native coding agents"></a>
  <a href="#status--current-limits"><img src="https://img.shields.io/badge/platforms-macOS%20arm64%20%7C%20Linux%20x64%2Farm64-dc1f3a?style=flat-square&labelColor=1a1717" alt="macOS arm64, Linux x64 and arm64"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-dc1f3a?style=flat-square&labelColor=1a1717" alt="MIT License"></a>
</p>

[Install](#install) &nbsp;·&nbsp; [Agents](#agent-integrations) &nbsp;·&nbsp; [Benchmarks](#benchmarks) &nbsp;·&nbsp; [Architecture](#architecture) &nbsp;·&nbsp; [CLI](#usage) &nbsp;·&nbsp; [MCP](#mcp) &nbsp;·&nbsp; [Limits](#status--current-limits) &nbsp;·&nbsp; [Docs site](https://zozi96.github.io/spoor/)

</div>

## Install

No Blood or Clang required:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh
```

Then index a repository once and search it:

```sh
spoor index ~/code/my-repo
spoor search 'fn handle_request' ~/code/my-repo
spoor doctor      # checks the binary, the daemon and your agents
```

The installer downloads the latest release for **macOS arm64**, **Linux x86-64** or **Linux arm64**, verifies its SHA-256 checksum against `SHA256SUMS.txt`, installs to `~/.local/bin/spoor`, and runs `spoor setup` for any agent it detects.

> [!WARNING]
> **Pre-alpha foundations, stated upfront.** spoor is pinned to Blood `0.0.22`, a young language that changes fast. The engine is lexical (no AST or LSP), Windows has no prebuilt binary, and there is no PCRE lookaround. Read [status and current limits](#status--current-limits) before adopting it.

<details>
<summary><strong>Choose a version, a folder, or skip agent setup</strong></summary>

<br>

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh -s -- --version 0.3.0 --dir /usr/local/bin --no-setup
# or: SPOOR_VERSION=0.3.0 SPOOR_INSTALL_DIR=/usr/local/bin SPOOR_NO_SETUP=1
```

</details>

<details>
<summary><strong>Build from source (pinned Blood 0.0.22 and Clang 16+)</strong></summary>

<br>

```sh
git clone https://github.com/Zozi96/spoor.git && cd spoor
./build.sh            # produces ./spoor
```

There are no custom C or Rust files: the regex engine, directory walker, and cross-platform filesystem watcher are Blood packages pinned in `package.lock`. (`package.blood` declares two libc symbols: `setsockopt`, for socket timeouts and Blood's built-in `std.os.Libc`, and on Linux `mallopt`, for the heaps of a cold **Index** build.)

</details>

## Why spoor?

Agents search, navigate and edit code constantly, and pay twice: in wall-clock time when tools re-scan the tree or spawn heavy AST/LSP servers, and in context window when matches or whole files arrive unbounded.

| What you get | How it works |
|---|---|
| **Search from an index** | Trigrams nominate candidate files; every match is then verified against live content. A stale index can over-include, but never hides a hit. |
| **Results that are never old** | One daemon per user watches your repos and drains file events at query time, with 0 ms of lag. |
| **Output that fits** | Definitions first, per-file caps, and a hard token budget. Whatever is left out is counted, and a cursor continues from there. |
| **Memory of what was sent** | Lines your agent already has in context come back as short references instead of being repeated. |
| **A graph for zero tokens** | Callers, callees, impact, import cycles and dead code for 15 languages, with a stated confidence on every edge. |
| **Edits with a safety net** | Multi-file renames and replacements start as a dry-run diff, apply atomically and roll back on failure. |

<details>
<summary><strong>The same in engineering detail</strong></summary>

<br>

- **User-Cache `BGIDX002` + Zero-Token `BGGPH001`.** Stores `base.bgi` + `delta.bgi` (with indexed `--hidden` coverage and daemon-served `mtime_ns`) alongside a single-pass **Code Graph** (`graph.bgi` + `graph_delta.bgi`) in `~/.cache/spoor/indexes/<hash>/` (zero git pollution; `--local` opts into `<repo>/.spoor/`). **0 LLM tokens**, 0 external deps.
- **Fast Parallel Scan & Global Daemon.** True parallel walk+search pipeline with hoisted AVX2/Teddy multi-literal SIMD prefiltering (`std.simd.u8x32`), zero-extra-`stat` ranking, and a resident per-user daemon draining `pkg/watch` synchronously with **0 ms lag** over a shared `256 MiB` LRU RAM cache.
- **Compact JSON `v2`, Surgical Read & Live Journal.** MCP defaults to compact `spoor.search/v2` (`--schema v1` preserved), pairs with **Surgical Read** (`read_code`), zero-walk `find_files`, unified **Session** memory across read tools, and `workspace_changes` tracking added, modified, deleted files, symbol diffs, and **Dangling References**.
- **Tiered Structured Edits & 7-Tool MCP.** All v0.3 capabilities fit in **7 polymorphic MCP tools** (zero schema bloat) with granular CLI subcommands. `edit_code` enforces dry-run **Edit Plans** + optimistic `Ident` + atomic rollback on multi-file edits and `expected_hash` on single-file edits, with post-edit **Dangling Reference** checks.

</details>

## Agent integrations

```sh
spoor setup       # detect and configure every installed agent
spoor doctor      # verify the binary, the daemon and each recorded config
```

| Agent | Connects through |
|---|---|
| **Claude Code** | MCP, hooks, skill, rules |
| **Codex** | MCP, hooks, skill, `AGENTS.md` |
| **Antigravity** | Plugin, hooks, skill, rules |
| **OpenCode** | JS plugin, MCP, skill |
| **Grok Build** (TUI and Desktop) | MCP, hooks, skill, rules |
| **Hermes Agent** | Python plugin, MCP, skill |

Or install it from the agent's own marketplace:

```sh
claude plugin marketplace add Zozi96/spoor && claude plugin install spoor@spoor
codex plugin marketplace add Zozi96/spoor && codex plugin add spoor@spoor
npx skills add Zozi96/spoor      # the skill alone
```

Hooks send `grep`, `rg` and `find` calls to the index when spoor finds what they would find, and session start warms the daemon. They never block or approve an edit and **never index silently**. Setup is reversible with `spoor setup --remove`.

**Claude Code** asks before each spoor call until you allow it, so until then the hook leaves searches with `Grep`. To allow the five tools that only read, run `spoor setup --agent claude --allow-tools`. Note that `Read(...)` deny rules do not apply to MCP tools. **Codex** runs new hooks only after you approve them in `/hooks`.

<details>
<summary><strong>What each integration installs, and when hooks activate</strong></summary>

<br>

`spoor` ships embedded offline templates, `PreToolUse` redirection in indexed repos (any size) or unindexed repos with **≥500 examinable files**, `Glob`/`find`/`fd` → `find_files` redirection, full `Grep`/`rg` flag capture (`-g`, `-t`, `-T`, `-A/-B/-C`, `-U`), fan-out and **Dangling Reference** notes on file deletion or removed/renamed **Definitions** (advice that neither blocks nor approves the call), and non-mutating `SessionStart` hooks that warm the daemon and emit a `<250`-token hot map or index hint — **never auto-indexing silently**.

| Agent | MCP (7 tools) | Skill | Rules | `PreToolUse` Redirect & Guardrail | `SessionStart` | Native Bundle |
|---|:---:|:---:|:---:|---|---|---|
| **Claude Code** | `~/.claude.json` (`.mcp.json`) | `~/.claude/skills/spoor/` | `~/.claude/rules/spoor.md` | `Grep`, `Glob`, `Bash`, `Edit\|MultiEdit\|Write` (note) | Warm / hot map / hint | `.claude-plugin/`, `.mcp.json`, `hooks/hooks.json` |
| **Antigravity** | `mcp_config.json` | Plugin skill | `rules/AGENTS.md` | `run_command`, `grep_search`, `find_by_name`, edits (note) | `injectSteps` + hot map | `integrations/antigravity/` (root `hooks.json`) |
| **Codex** | `config.toml` | `~/.codex/skills/spoor/` | `AGENTS.md` block | `Bash`, `apply_patch` (note) | Warm / hot map / hint | `.codex-plugin/`, `.agents/plugins/`, `hooks/codex-hooks.json` |
| **OpenCode** | `opencode.json(c)` (auto V2/V1) | `skills/spoor/` | Skill + MCP instructions | `tool.execute.before` in V1, `ctx.tool.hook` in V2 (note in the tool result) | Hot map in the system prompt | `integrations/opencode/` (`index.js`, zero deps) |
| **Grok Build** *(TUI + Desktop)* | `config.toml` (+ `~/.cursor/mcp.json`) | `~/.grok/skills/spoor/` | `spoor.md` (+ `.mdc`) | Shell, `grep`, edits (note); searches only in Desktop | Silent warm (TUI), hot map (Desktop) | `.cursor-plugin/`, `hooks/cursor-hooks.json` |
| **Hermes Agent** | `config.yaml` | `$HERMES_HOME/skills/spoor/` | Project `AGENTS.md` block | `pre_tool_call` (note through `transform_tool_result`) | Silent warm | `integrations/hermes/` (`__init__.py`, stdlib only) |

</details>

Guides: [capability matrix](docs/integrations/README.md) · [let your agent do the setup](docs/integrations/agent-setup.md) · [manual setup](docs/integrations/manual-setup.md) · design ([ADR-0003](docs/adr/0003-agent-integrations.md), [ADR-0007](docs/adr/0007-hooks-that-do-not-decide.md)) · [Claude Code evals](evals/README.md)

## Benchmarks

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/benchmarks-dark.svg">
  <img src="docs/assets/benchmarks-light.svg" alt="spoor against tgrep-serve on 51,008 files: 1.5 to 15.3 times faster per query, a 22 times smaller index and a 6.4 times faster cold build." width="100%">
</picture>

The red bar stops when spoor has its answer; the hatching is how long you would still be waiting. For the agent side: `spoor explore QuerySet` answers in **503 tokens**, where `rg` needs 67,748.

<details>
<summary><strong>Every benchmark suite, summarised</strong></summary>

<br>

- **v0.3.0 4-axis suite (`bench/bench_v03.py`, 0 LLM tokens):** measures Axis 1 (search, parallel `--scan`, `find_files`, JSON `v2` vs `v1` vs `rg -n` on 500- and 7,000-file polyglot corpora), Axis 2 (**Code Graph** single-pass cold build, disk footprint, user-cache isolation, warm persistent MCP latencies, and **7/7** PipesHub-style incremental consistency), Axis 3 (**Structured Edits** & **Dangling Reference** deletion safety), and Axis 4 (15-task MCP eval including full `tools/list` schema overhead). See [BENCHMARKS.md](BENCHMARKS.md#spoor-v030-4-axis-benchmark-results).
- **v0.2.0 agent benchmarks (§6, Blood 0.0.22):** definition recall in the first page is **98–100%** (ranked) vs **21–60%** (walk) on Django Python (500–2,000 tok) and **100% vs 0%** on the `synth51k` Rust overlay; `spoor explore QuerySet` runs in **503 tokens** (2,269 B MCP) vs `rg`'s 67,748 tokens; MCP 6-task eval passes **6/6** in 11,619 B (vs CodeGraph 1.6.7's 5/6 in 30,305 B).
- **Raw search speed (historical `bloodgrep` 0.1.2 / Blood 0.0.21, median of 7, `-l` mode):** `spoor-daemon` beats `tgrep-serve` across every query on both corpora (**1.5×–15.3× faster**), and `spoor-disk` (`--no-daemon`) beats `tgrep-disk` across every query (**2.3×–15.0× faster**).
- Cold **Index** build is **935 ms** vs tgrep's **5,964 ms** on 51k files (**6.1 MB** vs **133.9 MB**, **22.0× smaller**) and **401 ms** vs **2,131 ms** on Django (**7.2 MB** vs **43.0 MB**, **6.0× smaller**).

</details>

<details>
<summary><strong>Raw timings: synthetic 51k corpus and a real Django clone</strong></summary>

<br>

**Generated corpus — 51,006 searchable files (ms):**

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|
| `ZQX_NEEDLE_SYMBOL` (6 files) | 4.6 | **4.1** | 436.3 | 313.9 | 1,473.6 | 43.6 | 6.8 |
| `fn [a-z_]+_handler` (1,021 files) | **6.3** | 12.9 | 390.3 | 272.7 | 1,546.4 | 80.4 | 39.7 |
| `compute_total` (51,006 files) | **118.1** | 322.8 | 418.0 | 809.8 | 1,324.8 | 1,900.9 | 1,752.4 |
| `[0-9]{4}` (51,006 files) | **115.0** | 316.7 | 441.6 | 760.7 | 1,389.9 | 2,117.3 | 1,755.7 |
| `// def fake(` fixed (0 files) | 3.9 | **3.0** | 400.1 | 324.1 | 1,477.6 | 44.9 | 12.0 |

**Real Django clone — 7,109 files / 5,670 examinable (ms):**

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | git grep | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|
| `class QuerySet` (4 files) | **4.6** | 7.0 | 194.8 | 94.4 | 393.8 | 70.4 | 16.2 | 7.7 |
| `def [a-z_]+_handler` (37 files) | **5.9** | 8.6 | 188.8 | 87.1 | 424.0 | 299.7 | 23.1 | 10.0 |
| `from django` (2,300 files) | **10.7** | 27.5 | 206.3 | 117.3 | 391.0 | 80.3 | 177.4 | 72.5 |
| `[0-9]{4}` (2,766 files) | **14.3** | 48.5 | 199.6 | 124.9 | 389.5 | 205.4 | 646.9 | 98.1 |
| `def get` fixed (468 files) | **6.1** | 11.9 | 198.0 | 124.2 | 436.5 | 71.5 | 61.9 | 21.1 |

</details>

Methodology, agent evals and reproduction scripts are in **[BENCHMARKS.md](BENCHMARKS.md)**.

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture-dark.svg">
  <img src="docs/assets/architecture-light.svg" alt="A query travels from your agent through the CLI or MCP server, the global daemon and the mmap index to verification and the token budget. The index lives in the user cache as base.bgi, delta.bgi, graph.bgi and graph_delta.bgi." width="100%">
</picture>

**The index stores facts, never verdicts.** It only nominates files; what you read is always checked against the file on disk. When spoor cannot use the index it falls back to a scan and says why on `stderr`. Degradation is declared, never silent.

<details>
<summary><strong>Segments, the Code Graph, the journal and fallbacks</strong></summary>

<br>

- **Index = facts, never verdicts.** `BGIDX002` stores `base.bgi` and `delta.bgi` (with `--hidden` coverage and daemon-served `mtime_ns`) in the user cache (`~/.cache/spoor/indexes/<hash>/` on Linux, or `<repo>/.spoor/` with `--local` / auto-detection) and only provides **Nomination**. Every reported match is verified in parallel against live file content with hoisted AVX2/Teddy SIMD fast paths and a linear-time regex engine.
- **Single-pass zero-token Code Graph (`BGGPH001`).** Built alongside `base.bgi` in a single file-read pass, `graph.bgi` + `graph_delta.bgi` store compact **Definition** records, resolved imports, inheritance edges, and call edges with explicit **Edge Confidence** (`import_resolved`, `scope_resolved`, `name_match`). Zero LLM tokens, zero embeddings, zero external parsers.
- **0 ms daemon freshness & Journal.** In daemon mode, every **Query** drains queued `pkg/watch` events synchronously, maintains `GraphOverlay` and the bounded in-memory **Journal** (added, modified, and deleted paths plus symbol signature snapshots), auto-persists dirty overlays to `delta.bgi` / `graph_delta.bgi`, and compacts when stale IDs exceed **15%** or overlay files exceed **2,000**. Pass `--no-daemon` to read `mmap` segments directly, or `--fresh` for a parallel walk+stat sweep.
- **Declared degradation, never silent.** Whenever a valid **Index** exists, `search` uses it regardless of repo size (`--hidden` is indexed directly in `BGIDX002`). When broadened filters (`--no-ignore`, `--include-noise`) exceed index scope or a **Query** has no **Required Text** (3+ literal bytes in every alternative), `spoor` degrades transparently and explains why on `stderr`.
- **Scoped, version-bound segments.** An older `BGIDX001` **Index** triggers a clean rebuild with an explicit notice; `graph.bgi` and `graph_delta.bgi` bind to `base.header_hash`.

</details>

## Usage

**Index and lifecycle**

```sh
spoor index <repo> [--rebuild] [--no-daemon] [--local]  # build/update BGIDX002 + BGGPH001
spoor status <repo>                                     # parallel status + daemon state
spoor drop <repo>                                       # detach from daemon and delete index
```

**Search, find files and read**

```sh
spoor search <pattern> <repo>                           # ranked/walk search
spoor search <pattern> <repo> -g '*.py' -T test -C 2    # glob, type, budgeted context
spoor search -U 'SPAN_START\nSPAN_END' <repo>           # multiline search
spoor search --expr 'ALPHA AND BETA NOT SKIP' <repo>    # boolean/proximity (--and/--not/--near)
spoor search <pattern> <repo> --json [--schema v1|v2]   # v1 default on the CLI, compact v2 in MCP
spoor search <pattern> <repo> -l | --scan | --no-daemon | --fresh
spoor files [query] [repo] [-g GLOB] [-t TYPE] [--json] # zero-walk daemon RAM file finder
spoor read <file[#Lline|:start-end]> [--symbol NAME | --enclosing | --outline] [-C N] [--json]
```

<details>
<summary><strong>Workspace changes and the Code Graph</strong></summary>

<br>

```sh
spoor changes [--mode files|symbols|dangling] [repo] [--removed-def NAME] [--json]
spoor def <name> [path] | --outline <file>              # definitions (15 Tier-1 + Tier 2)
spoor refs|callers|callees <name> [path]                # classified refs & approx callers/callees
spoor explore <name> [path] [--graph] [--budget 1000]   # defs + callers + callees + refs
spoor impact <target|--changed> [path] [--hops N]       # bounded N-hop blast radius
spoor path <from> <to> [path] [--max-depth N]           # shortest call path (BFS)
spoor deps [file] [path] [--mode importers|dependencies|cycles|all]  # Tarjan SCC cycles
spoor dead [path] [--scope PREFIX]                      # unreferenced defs (w/ caveats)
spoor arch [path] [--top N]                             # Architecture Map (PageRank + communities)
```

</details>

<details>
<summary><strong>Structured Edits</strong></summary>

<br>

```sh
spoor rename <old> <new> [path] [--apply] [--dry-run] [--json]  # multi-file rename (dry-run default)
spoor replace <find> <repl> [path] [-F] [-g GLOB] [--apply]     # scoped multi-file replace (dry-run default)
spoor edit <file> <symbol> --expected-hash H --body CODE [--insert-after] [--dry-run]  # single-file edit
```

</details>

<details>
<summary><strong>Daemon, integrations and MCP</strong></summary>

<br>

```sh
spoor daemon start [--cache-mb N] | stop | status
spoor setup [--agent LIST|all] [--scope user|project] [--dir PATH] [--allow-tools] [--dry-run] [--remove]
spoor doctor [--agent LIST|all] [--scope user|project] [--dir PATH]
spoor hook <pre-tool|session-start> [--agent NAME]
spoor uninstall [--keep-integrations] [--dry-run] [--yes]
spoor mcp [--timeout 30]                                # MCP server on stdio (7 tools)
```

</details>

### MCP

Point any MCP host at the binary:

```json
{ "mcpServers": { "spoor": { "command": "spoor", "args": ["mcp"] } } }
```

| Tool | What it does |
|---|---|
| `search_code` | Regex, literal, boolean and proximity search within a token budget |
| `find_files` | File names, paths and globs straight from daemon memory |
| `read_code` | One definition, a line window or an outline, instead of a whole file |
| `graph` | Definitions, references, callers, impact, dependencies, dead code, architecture map |
| `workspace_changes` | What changed, which symbols moved, and what now dangles |
| `edit_code` | Rename, replace, edit or insert, as a dry-run diff first |
| `index_manage` | Status, build and drop |

<details>
<summary><strong>Every mode, annotation and schema</strong></summary>

<br>

| Tool | Annotations | Modes / Description |
|---|---|---|
| **`search_code`** | `read-only` | Indexed trigram + regex/Teddy SIMD search, `-g`/`-t`/`-T`, budgeted `-A/-B/-C`, `-U`, indexed `--hidden`, boolean/proximity algebra (`must`, `must_not`, `near_lines`, `expr`), `also` batch, ranking, **Rollups**, **Cursors**, **Session** memory (`deleted_since_sent` + `changed_since_sent`). Defaults to compact `spoor.search/v2` (`schema: "v1"` opt-in). Potentially expensive PikeVM queries verify inside the killable `mcp-worker` subprocess so `--timeout` aborts cleanly. |
| **`find_files`** | `read-only` | Zero-walk filename, path, glob, and **Near Miss** search straight from daemon RAM (`path_to_id`), ranked by recency, depth, and size (parallel walk fallback on unindexed repos). Emits `spoor.files/v1`. |
| **`read_code`** | `read-only` | **Surgical Read** over daemon `GlobalCache` RAM: fetches a **Definition** body (`symbol`), a ±N line window around `<path>#L<line>`, an `enclosing` **Definition**, or a file `outline` within a **Budget**, returning FNV-1a `content_hash` and participating in **Session** memory. Emits `spoor.read/v1`. |
| **`graph`** | `read-only` | Polymorphic zero-token **Code Graph** + symbol surface (`mode`): `explore`, `def` (incl. `outline`), `refs`, `callers`, `callees`, `impact` (N-hop + `changed`), `call_path`, `file_deps` (`importers`, `dependencies`, `cycles`, `all`), `dead_code`, and `arch_map` (**Architecture Map** hubs + communities). Emits `spoor.graph/v1` (and `v1` symbol/ref schemas for compat) with explicit **Edge Confidence**. |
| **`workspace_changes`** | `read-only` | Live workspace awareness (`mode`): `files` (added, modified, deleted from daemon **Journal**), `symbols` (added, signature-changed, deleted **Definitions**), and `dangling` (**Dangling References** to deleted files or removed/renamed **Definitions**, skipping comments/strings). Emits `spoor.changes/v1`. |
| **`edit_code`** | `destructive` | **Structured Edits** (`mode`): `rename_symbol`, `batch_replace`, `edit_symbol`, `insert_after_symbol`. Multi-file ops default to `dry_run=true` (**Edit Plan** unified diff) and require confirmation + optimistic `Ident` + atomic rollback to apply; single-file ops accept `dry_run=false` when `expected_hash` is supplied. Synchronously refreshes `delta.bgi`, `graph_delta.bgi`, `GlobalCache`, and `Memory`, and reports post-edit **Dangling References**. |
| **`index_manage`** | `idempotent` / `destructive` | Unified index lifecycle (`action`: `"status"`, `"build"` with optional `rebuild`/`no_daemon`/`local`, or `"drop"`). |

</details>

A search that takes longer than **10 seconds** is stopped and returned as a tool error without results, so one slow pattern cannot block the server. For very large repositories, raise the limit with `"args": ["mcp", "--timeout", "30"]` (whole seconds). `spoor search` has no timeout limit.

### Reference

<details>
<summary><strong>Search options</strong></summary>

<br>

- `-i`, `--ignore-case` — match without regard to case (Unicode-aware).
- `-F`, `--fixed-strings` — the pattern is a literal string, not a regex.
- `-w`, `--word-regexp` — the match must be a whole word.
- `-U`, `--multiline` — allow patterns to match across line boundaries.
- `-g`, `--glob GLOB` — filter paths with gitignore-style globs (repeatable; leading `!` negates, supports `**` and `{a,b}`).
- `-t`, `--type TYPE` / `-T`, `--type-not TYPE` — include or exclude files by language/file type (repeatable; 30 canonical names plus aliases such as `rs`, `py`, `js`, `ts`, `c++`, `cs`, `rb`, `kt`, `sh`, `ps1`).
- `-A N`, `--after-context N` / `-B N`, `--before-context N` / `-C N`, `--context N` — **Budget**-bounded context lines around matches (honest match counts; omitted context lines counted explicitly).
- `--and TERM` / `--not TERM` / `--near N` / `--expr EXPR` — file/window boolean and proximity **Queries** (`A AND B NOT C`, `A NEAR/N B`) accelerated by **Index** **Nomination**.
- `--budget N` (alias `--max-tokens N`) — token **Budget** for the rendered output (default `2000`; `0` = unlimited).
- `--max-per-file N` — matching lines kept per file (default `5`; `0` = all).
- `--max-files N` — files shown at most (default `30`; `0` = unlimited).
- `--max-line-chars N` — clip longer lines around the match (default `180`; `0` = never).
- `--include-noise` — also search files excluded by the noise filter (lockfiles, generated files, `node_modules`, …).
- `--hidden` — also search hidden files and folders (indexed directly in `BGIDX002`).
- `--no-ignore` — do not apply `.gitignore` rules.
- `--json` — emit versioned JSON instead of text (`spoor.search/v1`; pass `--schema v2` for compact `spoor.search/v2`, the default in MCP), best matches first.
- `--schema v1|v2` — select JSON output schema (`v1` with per-match `id`, the CLI default, or compact `v2`).
- `--order ranked|walk|recent` — best matches first, by path, or newest files first. Default: `ranked` for `--json` and MCP, `walk` for plain text.
- `--also PATTERN` — one more search in the same call and budget, up to 10 in all. `--timeout S` limits such a call.
- `--modified-since AGE|TIME` — only files changed since then, such as `2h`.
- `--changed-this-session` — only files changed since the daemon began to watch the repo (in MCP: since the server started).
- `--session NAME` — with `--json`: do not repeat lines that `NAME` was already sent, see [Session memory](#session-memory).
- `--seen refs|delta|full` — how to treat those lines: name them, only count them, or send them again.
- `--stats` — what the response cost, on stderr.
- `--cursor TOKEN` — continue a ranked result, or open one group of its rollup. Repeat the pattern, path and options it came from.
- `--overview`, `--no-overview` — always or never count matches by folder, extension and top files. Default: when a ranked page leaves out most of 20 files or more.
- `--files-only` — print only paths and match counts of matching files.
- `-l`, `--files-with-matches` — print plain matching file paths only (early exit on first match; no counts, `scope:`, or omitted notice).
- `--scan` — never use the **Index**; read every file in parallel.
- `--index` — use the **Index** even when unindexed threshold rules differ.
- `--no-daemon` — bypass the global daemon and read `base.bgi` + `delta.bgi` (and `graph.bgi` + `graph_delta.bgi`) directly via `mmap`.
- `--fresh` — force a parallel walk+stat freshness check against disk.

`--scan` and `--index` conflict: passing both is a usage error (exit `2`).

</details>

<details>
<summary><strong>Compact JSON <code>v2</code> &amp; Ranked pages</strong></summary>

<br>

`--json`, MCP `search_code`, and text with `--order ranked` spend the **Budget** on the most useful matches: definitions, then other code, then docs, tests, and vendored or generated files; within each, rare terms, short paths and recently changed files first. Repeated identical lines come after everything new. The order is the same with the daemon, `--no-daemon` and `--scan`. What does not fit is counted, and `next` (in text, `next cursor: …`) continues right after it.

`spoor.search/v2` groups matches under each file using compact keys (`l`, `t`, omitting default `ctx`/`clipped`/`repeats` and dropping redundant `<path>#L<line>` `id` handles) and trims default small-needle metadata while keeping all honesty counters (`total_matches`, `files`, `omitted`, `next`, `partial`, `changed_since_sent`, `deleted_since_sent`). Pass `--schema v1` (MCP `schema: "v1"`) for the legacy `spoor.search/v1` contract. Details: [ADR-0005](docs/adr/0005-agent-output-contract-and-ranking.md) and [ADR-0006](docs/adr/0006-v03-architecture-and-roadmap.md).

</details>

<a id="session-memory"></a>

<details>
<summary><strong>Session memory</strong></summary>

<br>

In MCP, the daemon remembers which lines each **Session** was sent across **`search_code`**, **`read_code`**, and **`graph`**. Lines that are proven unchanged come back as references, and their part of the **Budget** goes to new ones:

```
[in context: src/auth.rs:40-41,68, unchanged]
src/login.rs (1 matches)
  L12: let token = parse_token(raw);
```

- **`seen`** is `refs` (default), `delta` (known lines are only counted, in `session`) or `full` (everything again). `SPOOR_SEEN` sets the default for an MCP server; `full` turns this off.
- **Changed & deleted files are flagged:** `changed_since_sent` and `deleted_since_sent` in JSON, explicit notices in text.
- **Unchanged is proven or not said.** The daemon must have watched the file without a gap, and its status on disk must be the same. After a restart, an overflow or a rebuild, or without the daemon, everything is sent again.
- **A session** is one MCP server process, or the name in `SPOOR_SESSION` or in the argument `session`. Subagents that share a server need a `session` name of their own.
- **On the CLI** nothing is held back unless you pass `--json --session NAME`. Text output always shows everything.

Details and limits: [ADR-0005 §11](docs/adr/0005-agent-output-contract-and-ranking.md#11-session-memory-v02-c2) and [ADR-0006 §3, §5](docs/adr/0006-v03-architecture-and-roadmap.md).

</details>

<details>
<summary><strong>Empty results</strong></summary>

<br>

A search that finds nothing says why, with counts from that search:

```
$ spoor search get_user_name .
spoor: nothing in 3 text files; not searched: 4 by ignore rules (--no-ignore), 2 hidden (--hidden), 2 as noise (--include-noise), 2 binary
spoor: did you mean: getUserName (3 matches in 2 files)
```

- **In JSON**, `diagnostics` has the `route` (`index` or `scan`, with `why`), the state of the `index` (`none`, `unused`, `current`, `live` with the daemon, `unchecked`, or `stale` with the numbers in `behind`), and `skipped` with `ignored`, `hidden`, `noise`, `binary`, `unreadable` and `outside_path`.
- **`suggestions`** are **Near Miss** names from the searched files that differ in case (`case`), word style (`style`), or a typo (`similar`), each verified before being suggested (at most 5).
- **Time:** an explanation takes at most about 2 seconds. What there was no time for is left out, and `partial` says so.

</details>

<details>
<summary><strong>Output safety &amp; Unicode</strong></summary>

<br>

Text output that leaves something out says how much in its last line (also with `--files-only`); `-l` / `--files-with-matches` omits counts, `scope:`, and the omitted notice. In text mode, control characters other than tabs are escaped as `\u{a}`, and a file name that starts like another output line gets a `./` prefix so neither names nor matched lines can spoof output; `--json` carries both verbatim. Regex and `-F` searches share one engine, so `-i` and `-w` follow Unicode in both (`-F -i año` finds `AÑO`).

</details>

<details>
<summary><strong>Exit codes</strong></summary>

<br>

- `search`, `def`, `refs`, `callers`, `callees`, `explore`, `files`, `changes`: `0` when matched/found, `1` when nothing matched, `2` on usage errors or refused patterns. A missing search path prints `no folder at …` on `stderr` and exits `2` — with `--json` too (no JSON emitted).
- `status`: `1` when no usable **Index** exists.
- `daemon status`: `1` when the daemon is not running.
- `index` / `drop`: `1` on failure. `drop` is idempotent: dropping a repo without an **Index** prints `no index present for …` and exits `0`.
- `uninstall`: `1` on failure or cancellation.

</details>

<details>
<summary><strong>Storage &amp; daemon environment variables</strong></summary>

<br>

- `SPOOR_CACHE_DIR` — overrides the default user-cache **Index** / **Code Graph** root (defaults to `$XDG_CACHE_HOME/spoor/indexes` or `~/.cache/spoor/indexes` on Linux, `~/Library/Caches/spoor/indexes` on macOS, `%LOCALAPPDATA%\spoor\indexes` on Windows). Pass `spoor index --local` to store under `<repo>/.spoor/` instead.
- `SPOOR_RUNTIME_DIR` — overrides the per-user daemon runtime directory (`0700` / `0600` permissions; loopback `127.0.0.1` TCP with a 256-bit auth token).
- `SPOOR_CACHE_MB` (default `256`) — shared LRU RAM cache cap (files > `4 MiB` are not cached).
- `SPOOR_REPO_IDLE_S` (default `1800`) — idle repo detach timeout.
- `SPOOR_DAEMON_IDLE_S` (default `900`) — idle daemon self-exit timeout with zero attached repos.

</details>

<details>
<summary><strong>Uninstall</strong></summary>

<br>

`spoor uninstall` removes the running binary, verified symlinks or hardlinks pointing to it found via `argv[0]`, `PATH`, or `~/.local/bin`, and (unless `--keep-integrations` is passed) only the agent integration entries recorded by `spoor setup`. It prompts on a terminal (requiring `--yes` non-interactively), supports `--dry-run`, and leaves repository source files and cached/local **Index** directories untouched.

</details>

<a id="status--current-limits"></a>

## Status and current limits

- **Blood `0.0.22` is pre-alpha:** `spoor` is written 100% in [Blood](https://github.com/anomalyco/blood), a young pre-alpha language whose compiler and standard library evolve rapidly. `spoor` pins Blood **0.0.22** strictly; newer Blood releases may break source builds until updated. Use the prebuilt binary installer below if you do not plan to build from source.
- **Platform & CI coverage:** Prebuilt binaries and CI cover **Linux x86-64 / arm64** and **macOS arm64** (no Intel macOS release). **Windows** uses portable Blood `0.0.22` APIs (`mmap_ro_fd`, loopback TCP, `pkg/watch`, detached spawn) but has **no prebuilt binary and is untested in CI**.
- **Pure-Blood lexical engine (no AST or LSP dependency):** Definitions, the **Code Graph** (`BGGPH001`), and **Structured Edits** run deterministically in pure Blood with **0 LLM tokens** and no external `tree-sitter`/LSP processes. **15 Tier-1 languages** (Python, Go, Rust, Ruby, PHP, JS/TS, Kotlin, Swift, Blood, PowerShell, Shell, C#, Java, C, C++) plus Tier 2 generic coverage. Every **Code Graph** edge declares its **Edge Confidence** (`import_resolved`, `scope_resolved`, `name_match`). No PCRE lookaround/backreferences or `-z` compressed-archive search (regex cap `4,096 B`, `-F` literal cap `1 MiB`).
- **Index, freshness & cache boundaries:** **Index** and **Code Graph** segments live in the platform user cache by default (`~/.cache/spoor/indexes/<hash>/` on Linux, opt-in `--local` for `<repo>/.spoor/`, auto-detecting any existing `<repo>/.spoor/`). Unindexed repos below **500 examinable files** keep hooks inactive (indexed repos stay active at any size). Freshness relies on `mtime + size` — an edit that preserves both needs `spoor index --rebuild`. Broadened filters (`--no-ignore`, `--include-noise`) and queries without **Required Text** degrade explicitly on `stderr`; `--hidden` is covered directly in `BGIDX002`. The daemon's LRU RAM cache skips individual files larger than **4 MiB**.
- **Fast-moving agent schemas:** External coding-agent hook and plugin formats change quickly; run `spoor doctor` anytime to verify installed integrations.

## Built with Blood

spoor is a personal project by [Zozi](https://github.com/Zozi96), designed and written by one person, and it is implemented **100% in [Blood](https://github.com/anomalyco/blood)**, the pre-alpha systems language from Anomaly ([blood-lang.org](https://blood-lang.org)): the index, the **Code Graph**, the daemon, the MCP server, and all six agent integrations are Blood code, with no custom C or Rust. Blood is **pre-alpha** and changes fast, so spoor pins Blood **0.0.22** strictly; if you build from source, expect the pin to matter. The full documentation site lives at **[zozi96.github.io/spoor](https://zozi96.github.io/spoor/)**.

**Contributions and feedback are welcome.** Try it with your agent, open an [issue](https://github.com/Zozi96/spoor/issues) when something confuses it (or you), or send a PR: [CONTRIBUTING.md](CONTRIBUTING.md) covers building with the pinned Blood and running the test harnesses.

## Documentation

| Document | Purpose |
|---|---|
| **[Documentation site](https://zozi96.github.io/spoor/)** | Install, commands, architecture, MCP, integrations, benchmarks, and FAQ |
| **[BENCHMARKS.md](BENCHMARKS.md)** | 4-axis v0.3.0 suite, v0.2.0 agent evals, parity checks, historical SQLite comparison, and reproduction scripts |
| **[GLOSSARY.md](GLOSSARY.md)** | Domain vocabulary (**Query**, **Required Text**, **Index**, **Nomination**, **Scan**, **Budget**, **Code Graph**, **Edge Confidence**, **Journal**, **Dangling Reference**, **Surgical Read**, **Structured Edit**, **Edit Plan**, **Architecture Map**) |
| **[docs/integrations/README.md](docs/integrations/README.md)** | Capability matrix, hook policy, agent-delegated & manual setup guides |
| **[ADR-0001](docs/adr/0001-modular-layout.md)** | Modular layout and acyclic package boundaries |
| **[ADR-0002](docs/adr/0002-binary-index-and-global-daemon.md)** | Binary `mmap` index (`base.bgi` + `delta.bgi`) and global per-user daemon |
| **[ADR-0003](docs/adr/0003-agent-integrations.md)** | Multi-agent integration architecture, offline templates, and reversible state |
| **[ADR-0005](docs/adr/0005-agent-output-contract-and-ranking.md)** | Agent output contract, ranking, **Session** memory, and query-time symbols |
| **[ADR-0006](docs/adr/0006-v03-architecture-and-roadmap.md)** | v0.3 architecture: `BGIDX002`, **Code Graph** (`BGGPH001`), **Surgical Read**, **Structured Edits**, and 7-tool MCP consolidation |
| **[ADR-0007](docs/adr/0007-hooks-that-do-not-decide.md)** | Hooks redirect only to an equivalent search the agent may run, and notes never decide |
| **[evals/README.md](evals/README.md)** | Claude Code skill evaluation suite |

MIT licensed. See [LICENSE](LICENSE).
