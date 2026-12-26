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
  <a href="#mcp"><img src="https://img.shields.io/badge/MCP-7%20tools-dc1f3a?style=flat-square&labelColor=1a1717" alt="7 MCP tools"></a>
  <a href="#agent-integrations"><img src="https://img.shields.io/badge/agents-6%20native-dc1f3a?style=flat-square&labelColor=1a1717" alt="6 native coding agents"></a>
  <a href="#status--current-limits"><img src="https://img.shields.io/badge/platforms-macOS%20arm64%20%7C%20Linux%20x64%2Farm64%20%7C%20Windows%20x64%20(beta)-dc1f3a?style=flat-square&labelColor=1a1717" alt="macOS arm64, Linux x64 and arm64, Windows x64 (beta)"></a>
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
> **Pre-alpha foundations, stated upfront.** spoor is pinned to Blood `0.0.23`, a young language that changes fast. The engine is lexical (no AST or LSP), Windows x64 is **beta** (built on Blood's experimental Windows target), and there is no PCRE lookaround. Read [status and current limits](#status--current-limits) before adopting it.

<details>
<summary><strong>Windows x64 (beta) — PowerShell install</strong></summary>

<br>

Download the beta archive (`spoor-X.Y.Z-windows-x86_64-beta.zip`) and `SHA256SUMS.txt` from the [GitHub Releases](https://github.com/Zozi96/spoor/releases) page, verify the checksum, unpack `spoor.exe`, and add its folder to `PATH`:

```powershell
$ver = "X.Y.Z"
$archive = "spoor-$ver-windows-x86_64-beta.zip"
$base = "https://github.com/Zozi96/spoor/releases/download/v$ver"
$dir = "$env:LOCALAPPDATA\Programs\spoor"

Invoke-WebRequest "$base/$archive" -OutFile $archive
Invoke-WebRequest "$base/SHA256SUMS.txt" -OutFile SHA256SUMS.txt

$expected = ((Select-String -Path SHA256SUMS.txt -Pattern "\s$([regex]::Escape($archive))$").Line -split '\s+')[0].ToLowerInvariant()
$actual = (Get-FileHash -Algorithm SHA256 -Path $archive).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw "SHA-256 mismatch: $actual != $expected" }

New-Item -ItemType Directory -Force -Path $dir | Out-Null
Expand-Archive -Path $archive -DestinationPath $dir -Force
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$dir*") {
  [Environment]::SetEnvironmentVariable("Path", "$userPath;$dir", "User")
}
& "$dir\spoor.exe" --version
```

</details>

<details>
<summary><strong>Choose a version, a folder, or skip agent setup</strong></summary>

<br>

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh -s -- --version X.Y.Z --dir /usr/local/bin --no-setup
# or: SPOOR_VERSION=X.Y.Z SPOOR_INSTALL_DIR=/usr/local/bin SPOOR_NO_SETUP=1
```

</details>

<details>
<summary><strong>Build from source (pinned Blood 0.0.23 and Clang 16+)</strong></summary>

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
| **Results that stay fresh** | One daemon per user watches your repos and drains queued file events synchronously at query time (immediate on Linux; macOS FSEvents can arrive shortly after a write). |
| **Output that fits** | Definitions first, per-file caps, and a hard token budget. Whatever is left out is counted, and a cursor continues from there. |
| **Memory of what was sent** | Lines your agent already has in context come back as short references instead of being repeated. |
| **A graph for zero tokens** | Callers, callees, impact, import cycles and dead code for 15 languages, with a stated confidence on every edge. |
| **Edits with a safety net** | Multi-file renames and replacements start as a dry-run diff, apply atomically and roll back on failure. |

<details>
<summary><strong>The same in engineering detail</strong></summary>

<br>

- **User-Cache `BGIDX002` + Zero-Token `BGGPH001`.** Stores `base.bgi` + `delta.bgi` (with indexed `--hidden` coverage and daemon-served `mtime_ns`) alongside a single-pass **Code Graph** (`graph.bgi` + `graph_delta.bgi`) in `~/.cache/spoor/indexes/<hash>/` (zero git pollution; `--local` opts into `<repo>/.spoor/`). **0 LLM tokens**, 0 external deps.
- **Fast Parallel Scan & Global Daemon.** True parallel walk+search pipeline with hoisted AVX2/Teddy multi-literal SIMD prefiltering (`std.simd.u8x32`), zero-extra-`stat` ranking, and a resident per-user daemon draining `pkg/watch` synchronously over a shared `256 MiB` LRU RAM cache.
- **Compact JSON `v2`, Surgical Read & Live Journal.** MCP defaults to compact `spoor.search/v2` (`--schema v1` preserved), pairs with **Surgical Read** (`read_code`), zero-walk `find_files`, unified **Session** memory across read tools, and `workspace_changes` tracking added, modified, deleted files, symbol diffs, and **Dangling References**.
- **Tiered Structured Edits & 7-Tool MCP.** All capabilities fit in **7 polymorphic MCP tools** (zero schema bloat) with granular CLI subcommands. `edit_code` enforces dry-run **Edit Plans** + optimistic `Ident` + atomic rollback on multi-file edits and `expected_hash` on single-file edits, with post-edit **Dangling Reference** checks.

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

spoor against seven search tools and two code graphs, on **14 open-source projects in 13 languages**, from 503 files to 196,154, and on generated repositories of up to 51,008. All current figures come from one Linux x86-64 machine with 4 shared vCPUs. Explore the numbers on the [benchmarks page](https://zozi96.github.io/spoor/docs/benchmarks/), or read the method and raw results in [BENCHMARKS.md](BENCHMARKS.md).

### Search

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/benchmarks-dark.svg">
  <img src="docs/assets/benchmarks-light.svg" alt="Search times of eight tools on Django and on 51,008 generated files, one dot per query. spoor answers in 3 to 10 ms on Django and 2 to 79 ms on 51,008 files, 17.7 to 252 times faster than ripgrep. Its index is 9.3 times smaller than that of tgrep." width="100%">
</picture>

Against [ripgrep](https://github.com/BurntSushi/ripgrep), GNU `grep`, `git grep`, [ag](https://github.com/ggreer/the_silver_searcher), [ugrep](https://github.com/Genivia/ugrep), [tgrep](https://github.com/microsoft/tgrep), which also keeps an index, and bgrep, Blood's own searcher. spoor needs an index first; its cost is below, and in the next chart for real projects.

<details>
<summary><strong>Every timing, per query and tool</strong></summary>

<br>

**Django: 7,109 files, 110 MB (ms)**

| Query | Files | spoor | tgrep¹ | bgrep² | git grep | ugrep | ripgrep | grep -r | ag |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `class QuerySet` | 4 | **3.2** | 11.1 | 117.8 | 111.2 | 272.7 | 198.3 | 336.0 | 376.5 |
| `def [a-z_]+_handler` | 37 | **3.7** | 16.3 | 108.4 | 518.1 | 198.0 | 195.4 | 331.8 | 478.4 |
| `from django` | 2,300 | **7.4** | 137.3 | 176.5 | 118.8 | 197.0 | 206.5 | 301.9 | 380.2 |
| `[0-9]{4}` | 2,766 | **10.0** | 383.2 | 119.0 | 267.2 | 192.2 | 214.9 | 355.7 | 523.4 |
| `def get` | 468 | **3.9** | 43.4 | 221.1 | 168.6 | 195.1 | 188.2 | 337.4 | 369.5 |

**Synthetic 51k: 51,008 generated files, 168 MB (ms)**

| Query | Files | spoor | tgrep¹ | bgrep² | ugrep | ripgrep | grep -r | ag |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `ZQX_NEEDLE_SYMBOL` | 6 | **2.8** | 24.9 | 606.3 | 1,610.9 | 625.3 | 1,213.4 | 1,601.0 |
| `fn [a-z_]+_handler` | 1,021 | **4.1** | 62.7 | 600.9 | 878.1 | 627.7 | 1,317.0 | 3,116.7 |
| `compute_total` | 51,006 | **79.2** | 1,876.6 | 592.9 | 862.6 | 1,415.4 | 945.4 | 1,715.8 |
| `[0-9]{4}` | 51,006 | **79.0** | 2,247.4 | 510.6 | 873.8 | 1,394.9 | 1,106.0 | 3,329.4 |
| `// def fake(` | 0 | **2.5** | 23.0 | 588.4 | 1,285.5 | 621.6 | 1,093.8 | 12.2 |

Median of 7 runs with a warm cache (`grep -r`: 3), file names only (`-l`), spoor through its daemon. The synthetic repository is not a git one, so `git grep` does not apply.

1. tgrep prints every matching line instead of file names, so its times are not like for like.
2. bgrep was measured on the same machine in the run before this one.

**What the index costs**

| | spoor, code graph included | tgrep | CodeGraph |
|---|---:|---:|---:|
| Django, first index | **621.6 ms** | 1.96 s | 134.1 s |
| Django, size on disk | **12.4 MB** | 43.4 MB | 185.9 MB |
| Synthetic 51k, first index | **1.50 s** | 4.50 s | 2,390 s |
| Synthetic 51k, size on disk | **14.7 MB** | 136.8 MB | 278.4 MB |

</details>

### Real projects, from Bash-it to LLVM

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-projects-dark.svg">
  <img src="docs/assets/bench-projects-light.svg" alt="spoor on 14 open-source projects, from Bash-it with 503 files to LLVM with 196,154. A search for a rare name takes 3 to 47 ms at every size. The first index takes 109 ms for Bash-it, 26.4 s for the Linux kernel and 33.1 s for LLVM." width="100%">
</picture>

A repository 390 times larger does not make you wait 390 times longer: a rare name takes 3 to 47 ms in all of them. You pay for the first index once, and re-indexing an unchanged Linux kernel takes 0.7 s.

<details>
<summary><strong>Index and search times for the 14 projects</strong></summary>

<br>

Times come with the number of files that match. The patterns are in [BENCHMARKS.md](BENCHMARKS.md#index-and-search-per-corpus).

| Project | Files | First index | Re-index | Index size | Rare name | Regex | Common text |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bash-it (Bash) | 503 | 108.7 ms | 6.8 ms | 0.9 MB | **3.4 ms** (2) | 5.7 ms (176) | 5.1 ms (154) |
| Tokio (Rust) | 903 | 226.9 ms | 7.9 ms | 2.9 MB | **5.0 ms** (2) | 5.1 ms (83) | 8.3 ms (503) |
| FastAPI (Python) | 3,309 | 649.5 ms | 17.7 ms | 6.9 MB | **7.2 ms** (2) | 9.2 ms (537) | 12.3 ms (1,009) |
| Laravel (PHP) | 3,559 | 579.9 ms | 18.4 ms | 8.3 MB | **5.1 ms** (6) | 23.0 ms (963) | 24.1 ms (2,934) |
| PowerShell | 4,581 | 1.40 s | 32.7 ms | 9.1 MB | **3.0 ms** (1) | 4.8 ms (121) | 3.5 ms (256) |
| Rails (Ruby) | 5,086 | 820.2 ms | 30.5 ms | 11.1 MB | **3.6 ms** (2) | 27.6 ms (239) | 14.2 ms (1,333) |
| Django (Python) | 7,109 | 621.6 ms | 70.2 ms | 12.4 MB | **3.2 ms** (4) | 3.7 ms (37) | 7.4 ms (2,300) |
| Spring Boot (Java) | 12,013 | 1.39 s | 190.0 ms | 21.3 MB | **7.5 ms** (26) | 87.3 ms (2,664) | 120.6 ms (10,236) |
| Blood | 13,603 | 3.77 s | 32.3 ms | 31.4 MB | **3.0 ms** (1) | 9.2 ms (2,111) | 14.9 ms (5,648) |
| ASP.NET Core (C#) | 17,845 | 2.39 s | 143.4 ms | 28.4 MB | **3.4 ms** (11) | 18.7 ms (4,484) | 21.4 ms (11,086) |
| Kubernetes (Go) | 32,126 | 5.07 s | 254.8 ms | 63.3 MB | **28.6 ms** (1) | 138.1 ms (4,621) | 286.4 ms (19,514) |
| Next.js (TypeScript) | 37,797 | 2.83 s | 497.6 ms | 29.9 MB | **8.1 ms** (1) | 309.1 ms (5,298) | 13.6 ms (747) |
| Linux kernel (C) | 98,359 | 26.4 s | 702.4 ms | 228.7 MB | **7.9 ms** (11) | 10.6 ms (2,264) | 17.8 ms¹ (42,323) |
| LLVM (C++) | 196,154 | 33.1 s | 1.40 s | 259.5 MB | **46.5 ms** (454) | 28.6 s (4,906) | 7.9 ms¹ (12,389) |

1. Measured on its own after [#18](https://github.com/Zozi96/spoor/issues/18) was fixed, printing the first 30 files. The other times are from just before that fix.

</details>

### Code graph

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-graph-dark.svg">
  <img src="docs/assets/bench-graph-light.svg" alt="Code graphs of Django. spoor builds in 622 ms, CodeGraph in 134 s and Graphify in 174 s. On disk they take 12.4, 185.9 and 176.5 MB. The impact of QuerySet costs 1,445 tokens to read with spoor, 417,711 with CodeGraph and 16,645 with Graphify. spoor is also the fastest on impact, explore and callers." width="100%">
</picture>

[CodeGraph](https://www.npmjs.com/package/@colbymchenry/codegraph) and [Graphify](https://github.com/Graphify-Labs/graphify) answer the same questions about callers and impact. Graphify can also read documents and images, which spoor does not. On six agent tasks over MCP, spoor solved 6 of 6 and CodeGraph 5 of 6.

### Tokens

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/bench-tokens-dark.svg">
  <img src="docs/assets/bench-tokens-light.svg" alt="Tokens an agent reads per question, spoor against rg -n. Find a definition: 74 against 52,668. Explain a symbol: 533 against 52,668. Three searches at once: 1,928 against 53,557. Find the callers: 1,078 against 6,935. A rare name: 202 against 110. spoor puts 98 to 100% of definitions in the first page, against 21 to 60% in plain file order." width="100%">
</picture>

spoor answers with the definition, `rg` with every line that has the word. In a suite of 15 tasks over MCP (search, read, graph, changes and edits), spoor passes **15 of 15** with 1,938 tokens of answers, plus 2,605 for the tool list.

### When another tool is the better choice

- **One search in a repository you will not visit again.** Without an index spoor reads every file, and then it is about as fast as ripgrep: 89 to 132 ms against 86 to 198 ms on 7,000 files.
- **A rare name, when all you want is the line.** `rg -n` spends 110 tokens where spoor spends 202.
- **Listing files by name.** `find` takes 10.2 ms on 7,000 files and `spoor files` 13.4 ms, though spoor ranks them.
- **A regex without three fixed characters in a row.** The index cannot help, so spoor reads everything: 28.6 s on LLVM for `^[A-Za-z_]+::[A-Za-z_]+\(`.

<details>
<summary><strong>Every suite, and how to run it yourself</strong></summary>

<br>

| Suite | What it measures |
|---|---|
| [All rivals and projects](BENCHMARKS.md#v030-post-fix-completion-2026-12-24) | The figures above: search, index and code graph |
| [Four-axis suite](BENCHMARKS.md#spoor-v030-4-axis-benchmark-results) | Search, code graph, edits and deletion safety, and the 15 tasks over MCP |
| [Agent recall and tokens](BENCHMARKS.md#v020-agent-benchmarks-6) | Definitions in the first page and tokens per task |
| [Languages](BENCHMARKS.md#language-compatibility-tier-1-expansion-2026-12-24) | Projects, patterns and definitions checked against `grep` |
| [Result parity](BENCHMARKS.md#result-parity) | The index finds what a full scan finds |
| [Historical baseline](BENCHMARKS.md#results--synthetic-51k-corpus-ms-median-of-7--l-mode) | The first comparison, kept as history |

```sh
python3 bench/gen_corpus.py /tmp/corpus                                      # the 51,008 generated files
git clone --depth 1 https://github.com/django/django /tmp/django
SPOOR_BIN=./spoor python3 bench/bench_popular.py results.json --synth /tmp/corpus --django /tmp/django
python3 bench/bench_v03.py ./spoor --post-consolidate --markdown results.md  # the four axes, no model involved
```

</details>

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
- **Live daemon freshness & Journal.** In daemon mode, every **Query** drains queued `pkg/watch` events synchronously without waiting (immediate on Linux `inotify`; on macOS `FSEvents`, events can arrive shortly after a write), maintains `GraphOverlay` and the bounded in-memory **Journal** (added, modified, and deleted paths plus symbol signature snapshots), auto-persists dirty overlays to `delta.bgi` / `graph_delta.bgi`, and compacts when stale IDs exceed **15%** or overlay files exceed **2,000**. Pass `--no-daemon` to read `mmap` segments directly, or `--fresh` for a parallel walk+stat sweep.
- **Declared degradation, never silent.** Whenever a valid **Index** exists, `search` uses it regardless of repo size (`--hidden` is indexed directly in `BGIDX002`). When broadened filters (`--no-ignore`, `--include-noise`) exceed index scope or a **Query** has no **Required Text** (3+ literal bytes in every alternative), `spoor` degrades transparently and explains why on `stderr`.
- **Scoped, version-bound segments.** With an older `BGIDX001` **Index**, search scans and says so until the next `spoor index` rebuilds it; `graph.bgi` and `graph_delta.bgi` bind to `base.header_hash`.

</details>

## Usage

**Index and lifecycle**

```sh
spoor index <repo> [--rebuild] [--no-daemon] [--local]  # build or update the index and code graph
spoor status <repo>                                     # index health, pending changes, daemon state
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
spoor search <pattern> <repo> --also <pattern>          # several searches in one call and budget
spoor files [query] [repo] [-g GLOB] [-t TYPE] [--json] # find files by name, from daemon memory
spoor read <file[#Lline|:start-end]> [--symbol NAME | --enclosing | --outline] [-C N] [--json]
```

<details>
<summary><strong>Workspace changes and the Code Graph</strong></summary>

<br>

```sh
spoor changes [--mode files|symbols|dangling] [repo] [--since MS] [--deleted FILE] [--removed-def NAME] [--json]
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
spoor rename <old> <new> [path] [-g GLOB] [-t TYPE] [--include-strings] [--include-comments] [--apply]
spoor replace <pattern> <replacement> [path] [-F] [-g GLOB] [-t TYPE] [--apply]
spoor edit <file> <symbol> --expected-hash H --body CODE | --body-file FILE [--insert-after] [--dry-run]
```

`rename` and `replace` only show a diff until you pass `--apply`. `edit` writes at once, but only if the hash from `spoor read` still matches; without `--body` it reads the code from standard input.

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
| **`workspace_changes`** | `read-only` | Live workspace awareness (`mode`): `files` (added, modified, deleted from daemon **Journal**), `symbols` (added, signature-changed, deleted **Definitions**), and `dangling` (**Dangling References** to deleted files and removed/renamed **Definitions**, skipping comments/strings). `dangling` finds by itself what went away since the daemon began to watch; `deleted` and `removed_defs` ask about given names instead. Emits `spoor.changes/v1`. |
| **`edit_code`** | `destructive` | **Structured Edits** (`op`): `rename_symbol`, `batch_replace`, `edit_symbol`, `insert_after_symbol`. Multi-file ops default to `dry_run=true` (**Edit Plan** unified diff) and require `confirm: true` + optimistic `Ident` + atomic rollback to apply; single-file ops accept `dry_run=false` when `expected_hash` is supplied. Synchronously refreshes `delta.bgi`, `graph_delta.bgi`, `GlobalCache`, and `Memory`, and reports post-edit **Dangling References**. |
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
- `--index` — expect an **Index**: without one, the notice asks for `spoor index` even in a repo of under 2,000 files, where a scan is normally enough.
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

- `search`, `def`, `refs`, `callers`, `callees`, `explore`, `files`, `read`, `changes --mode dangling`: `0` when matched/found, `1` when nothing matched, `2` on usage errors or refused patterns. A missing search path prints `no folder at …` on `stderr` and exits `2` — with `--json` too (no JSON emitted).
- `impact`, `path`, `deps`, `dead`, `arch`, `changes --mode symbols`: `0` with an answer, also an empty one; `1` when the **Code Graph** could not be queried.
- `changes --mode files`: `1` only when nothing changed and the **Journal** is incomplete.
- `rename`, `replace`, `edit`: `1` when the edit was refused or failed. A failed edit of several files is rolled back.
- `status`: `1` when no usable **Index** exists.
- `daemon status`: `1` when the daemon is not running.
- `index` / `drop`: `1` on failure. `drop` is idempotent: dropping a repo without an **Index** prints `no index present for …` and exits `0`.
- `uninstall`: `1` on failure or cancellation.

</details>

<details>
<summary><strong>Environment variables</strong></summary>

<br>

- `SPOOR_CACHE_DIR` — overrides the default user-cache **Index** / **Code Graph** root (defaults to `$XDG_CACHE_HOME/spoor/indexes` or `~/.cache/spoor/indexes` on Linux, `~/Library/Caches/spoor/indexes` on macOS, `%LOCALAPPDATA%\spoor\indexes` on Windows). Pass `spoor index --local` to store under `<repo>/.spoor/` instead.
- `SPOOR_RUNTIME_DIR` — overrides the per-user daemon runtime directory (`0700` / `0600` permissions; loopback `127.0.0.1` TCP with a 256-bit auth token).
- `SPOOR_CACHE_MB` (default `256`) — shared LRU RAM cache cap (files > `4 MiB` are not cached).
- `SPOOR_REPO_IDLE_S` (default `1800`) — idle repo detach timeout.
- `SPOOR_DAEMON_IDLE_S` (default `900`) — idle daemon self-exit timeout with zero attached repos.
- `SPOOR_SESSION`, `SPOOR_SEEN` — name and default mode of the [session memory](#session-memory).
- `SPOOR_STATE_DIR` — where `spoor setup` records what it installed (default `~/.local/state/spoor`, or under `$XDG_STATE_HOME`).
- `CLAUDE_CONFIG_DIR`, `CODEX_HOME`, `GROK_HOME`, `HERMES_HOME`, `XDG_CONFIG_HOME` — setup follows them to each agent's configuration.

</details>

<details>
<summary><strong>Uninstall</strong></summary>

<br>

`spoor uninstall` removes the running binary, verified symlinks or hardlinks pointing to it found via `argv[0]`, `PATH`, or `~/.local/bin`, and (unless `--keep-integrations` is passed) only the agent integration entries recorded by `spoor setup`. It prompts on a terminal (requiring `--yes` non-interactively), supports `--dry-run`, and leaves repository source files and cached/local **Index** directories untouched.

</details>

<a id="status--current-limits"></a>

## Status and current limits

- **Blood is pre-alpha:** its compiler and standard library change fast, so spoor pins Blood **0.0.23** and a newer one may not build it. This only matters if you build from source; the [installer](#install) brings a ready binary.
- **Platform & CI coverage:** Prebuilt binaries and CI cover **Linux x86-64 / arm64**, **macOS arm64**, and **Windows x64 (beta)** (no Intel macOS release). Windows x64 ships as `spoor-X.Y.Z-windows-x86_64-beta.zip` built on Blood `0.0.23`'s experimental Windows target (`mmap_ro_fd`, loopback TCP, `pkg/watch`, detached spawn): `install.sh` and `tests/test_install.sh` are POSIX-only, symlink creation requires Developer Mode / elevated privilege (symlink-dependent unit checks are probed and skipped when denied), and POSIX `chmod` / newline-in-filename checks do not apply to NTFS.
- **Pure-Blood lexical engine (no AST or LSP dependency):** Definitions, the **Code Graph** (`BGGPH001`), and **Structured Edits** run deterministically in pure Blood with **0 LLM tokens** and no external `tree-sitter`/LSP processes. **15 Tier-1 languages** (Python, Go, Rust, Ruby, PHP, JS/TS, Kotlin, Swift, Blood, PowerShell, Shell, C#, Java, C, C++) plus Tier 2 generic coverage. Every **Code Graph** edge declares its **Edge Confidence** (`import_resolved`, `scope_resolved`, `name_match`). No PCRE lookaround/backreferences or `-z` compressed-archive search, inverted matches (`-v`) or replacement output (regex cap `4,096 B`, `-F` literal cap `1 MiB`).
- **Index, freshness & cache boundaries:** **Index** and **Code Graph** segments live in the platform user cache by default (`~/.cache/spoor/indexes/<hash>/` on Linux, opt-in `--local` for `<repo>/.spoor/`, auto-detecting any existing `<repo>/.spoor/`). Unindexed repos below **500 examinable files** keep hooks inactive (indexed repos stay active at any size). Freshness relies on `mtime + size` — an edit that preserves both needs `spoor index --rebuild`. Broadened filters (`--no-ignore`, `--include-noise`) and queries without **Required Text** degrade explicitly on `stderr`; `--hidden` is covered directly in `BGIDX002`. The daemon's LRU RAM cache skips individual files larger than **4 MiB**.
- **Fast-moving agent schemas:** External coding-agent hook and plugin formats change quickly; run `spoor doctor` anytime to verify installed integrations.

## Built with Blood

spoor is a personal project by [Zozi](https://github.com/Zozi96), designed and written by one person in [Blood](https://github.com/anomalyco/blood), the pre-alpha systems language from Anomaly ([blood-lang.org](https://blood-lang.org)). The index, the **Code Graph**, the daemon, the MCP server and the native installer for all six agents are Blood code, with no custom C or Rust.

**Contributions and feedback are welcome.** Try it with your agent, open an [issue](https://github.com/Zozi96/spoor/issues) when something confuses it (or you), or send a PR: [CONTRIBUTING.md](CONTRIBUTING.md) covers building with the pinned Blood and running the test harnesses.

## Documentation

| Document | Purpose |
|---|---|
| **[Documentation site](https://zozi96.github.io/spoor/)** | Install, commands, architecture, MCP, integrations, benchmarks, and FAQ |
| **[BENCHMARKS.md](BENCHMARKS.md)** | Every benchmark with its method, raw results, regressions found, and the scripts to repeat it |
| **[CHANGELOG.md](CHANGELOG.md)** | What changed in each version |
| **[CONTRIBUTING.md](CONTRIBUTING.md)** | Building with the pinned Blood and running the tests |
| **[GLOSSARY.md](GLOSSARY.md)** | Domain vocabulary (**Query**, **Required Text**, **Index**, **Nomination**, **Scan**, **Budget**, **Code Graph**, **Edge Confidence**, **Journal**, **Dangling Reference**, **Surgical Read**, **Structured Edit**, **Edit Plan**, **Architecture Map**) |
| **[docs/integrations/README.md](docs/integrations/README.md)** | Capability matrix, hook policy, agent-delegated & manual setup guides |
| **[ADR-0001](docs/adr/0001-modular-layout.md)** | Modular layout and acyclic package boundaries |
| **[ADR-0002](docs/adr/0002-binary-index-and-global-daemon.md)** | Binary `mmap` index (`base.bgi` + `delta.bgi`) and global per-user daemon |
| **[ADR-0003](docs/adr/0003-agent-integrations.md)** | Multi-agent integration architecture, offline templates, and reversible state |
| **[ADR-0004](docs/adr/0004-rename-to-spoor.md)** | Why bloodgrep became spoor |
| **[ADR-0005](docs/adr/0005-agent-output-contract-and-ranking.md)** | Agent output contract, ranking, **Session** memory, and query-time symbols |
| **[ADR-0006](docs/adr/0006-v03-architecture-and-roadmap.md)** | `BGIDX002`, **Code Graph** (`BGGPH001`), **Surgical Read**, **Structured Edits**, and 7-tool MCP consolidation |
| **[ADR-0007](docs/adr/0007-hooks-that-do-not-decide.md)** | Hooks redirect only to an equivalent search the agent may run, and notes never decide |
| **[evals/README.md](evals/README.md)** | Claude Code skill evaluation suite |

MIT licensed. See [LICENSE](LICENSE).
