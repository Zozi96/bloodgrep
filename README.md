<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/spoor-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/spoor-light.svg">
  <img src="docs/assets/spoor-light.svg" alt="spoor" width="460">
</picture>

<p><strong>Indexed code search built for coding agents, written in <a href="https://github.com/anomalyco/blood">Blood</a>.</strong></p>

<p>
  <a href="#install"><img src="https://img.shields.io/badge/version-0.2.0-dc1f3a?style=flat-square" alt="version 0.2.0"></a>
  <a href="https://github.com/anomalyco/blood"><img src="https://img.shields.io/badge/Blood-0.0.22%20pre--alpha-d97706?style=flat-square" alt="Blood 0.0.22 pre-alpha"></a>
  <a href="#mcp"><img src="https://img.shields.io/badge/MCP-7%20tools-06b6d4?style=flat-square" alt="MCP 7 tools"></a>
  <a href="#agent-integrations"><img src="https://img.shields.io/badge/Agents-6%20native-8b5cf6?style=flat-square" alt="6 native coding agents"></a>
  <a href="#benchmarks"><img src="https://img.shields.io/badge/vs%20tgrep-1.5x%E2%80%9315.3x-10b981?style=flat-square" alt="1.5x to 15.3x faster than tgrep-serve"></a>
  <a href="#status--current-limits"><img src="https://img.shields.io/badge/Platforms-macOS%20arm64%20%7C%20Linux%20x64%2Farm64-334155?style=flat-square" alt="Supported platforms"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-1f2937?style=flat-square" alt="MIT License"></a>
</p>

<p>
  <a href="#status--current-limits"><strong>Status &amp; Limits</strong></a> ·
  <a href="#install"><strong>Install</strong></a> ·
  <a href="#agent-integrations"><strong>Agent Integrations</strong></a> ·
  <a href="#benchmarks"><strong>Benchmarks</strong></a> ·
  <a href="#architecture"><strong>Architecture</strong></a> ·
  <a href="#usage"><strong>CLI &amp; MCP</strong></a> ·
  <a href="https://zozi96.github.io/spoor/"><strong>Docs Site</strong></a>
</p>

</div>

---

<a id="status--current-limits"></a>

> [!WARNING]
> **Read before adopting — Blood status & current limits**
>
> - **Blood `0.0.22` is pre-alpha:** `spoor` is written 100% in [Blood](https://github.com/anomalyco/blood), a young pre-alpha language whose compiler and standard library evolve rapidly. `spoor` pins Blood **0.0.22** strictly; newer Blood releases may break source builds until updated. Use the prebuilt binary installer below if you do not plan to build from source.
> - **Platform & CI coverage:** Prebuilt binaries and CI cover **Linux x86-64 / arm64** and **macOS arm64** (no Intel macOS release). **Windows** uses portable Blood `0.0.22` APIs (`mmap_ro_fd`, loopback TCP, `pkg/watch`, detached spawn) but has **no prebuilt binary and is untested in CI**.
> - **Line-based text search (not AST or a full `rg` replacement):** Query-time lexical definitions (`spoor def` / `find_symbol`, 0 index bytes, no AST); no context lines (`-A`/`-B`/`-C`), no glob/type filters (`-g`/`--glob`, `-t`/`--type`), no multiline (`-U`), and no PCRE lookaround/backreferences (regex cap `4,096 B`, `-F` literal cap `1 MiB`). Agent hooks automatically pass unsupported `grep`/`rg` commands through untouched.
> - **Index, freshness & cache boundaries:** Unindexed repos below **2,000 examinable files** **Scan** directly (once indexed, the **Index** is always used). Freshness relies on `mtime + size` — an edit that preserves both needs `spoor index --rebuild`. Broadened filters (`--hidden`, `--no-ignore`, `--include-noise`) and queries without **Required Text** degrade explicitly on `stderr`. The daemon's LRU RAM cache skips individual files larger than **4 MiB**.
> - **Fast-moving agent schemas:** External coding-agent hook and plugin formats change quickly; run `spoor doctor` anytime to verify installed integrations.

---

## Why spoor?

Agents search code constantly and pay twice: in wall-clock time when every **Query** re-scans the whole tree, and in context window when matches arrive unbounded.

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Compact Binary <code>mmap</code> Index</strong><br><br>
      Stores <code>base.bgi</code> + <code>delta.bgi</code> under <code>&lt;repo&gt;/.spoor/</code> with 257-entry trigram fanout, dense bitsets, and delta-varints. Uses <strong>Nomination</strong> only — it rules files out and never decides matches. <strong>6.1 MB</strong> vs tgrep's 133.9 MB on 51k files.
    </td>
    <td width="50%" valign="top">
      <strong>Global Per-User Daemon</strong><br><br>
      One resident daemon serves multiple repos over authenticated loopback TCP (256-bit token, <code>0600</code>), drains <code>pkg/watch</code> events synchronously with <strong>0 ms lag</strong>, and shares a zero-copy 16-shard slab LRU cache (default <code>256 MiB</code>).
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>Context-Window Budget</strong><br><br>
      Per-file match caps and a rendered-output token <strong>Budget</strong> (4 bytes per token, matching Prometheus' core formula) keep results bounded and predictable in text, plain <code>-l</code>, or stable JSON — never dropping output silently.
    </td>
    <td width="50%" valign="top">
      <strong>MCP + 6-Agent Native Suite</strong><br><br>
      <code>spoor mcp</code> exposes 7 annotated tools with <code>initialize.instructions</code> and a killable worker timeout. <code>setup</code>, <code>doctor</code>, and <code>hook</code> wire 6 coding agents offline from one binary with reversible state tracking.
    </td>
  </tr>
</table>

---

## Install

Install the prebuilt binary without cloning the repository (no Blood or Clang required):

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh
```

This downloads the latest release for **macOS arm64**, **Linux x86-64**, or **Linux arm64**, verifies its SHA-256 checksum against `SHA256SUMS.txt`, and installs `spoor` to `~/.local/bin/spoor`. See the [changelog](CHANGELOG.md) for what changed in each version.

> [!TIP]
> `install.sh` automatically runs `spoor setup` for any detected agents after verifying the binary. Pass `--no-setup` (or set `SPOOR_NO_SETUP=1`) to install only the binary.

Customize the version, destination, or setup behavior with flags or environment variables:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh -s -- --version 0.2.0 --dir /usr/local/bin --no-setup
# or: SPOOR_VERSION=0.2.0 SPOOR_INSTALL_DIR=/usr/local/bin SPOOR_NO_SETUP=1
```

<details>
<summary><strong>Build from source (requires pinned Blood 0.0.22 + Clang 16+)</strong></summary>

<br>

```sh
git clone https://github.com/Zozi96/spoor.git && cd spoor
./build.sh            # produces ./spoor
```

There are no custom C or Rust files: the regex engine, directory walker, and cross-platform filesystem watcher are Blood packages pinned in `package.lock`. (`package.blood` declares `setsockopt` solely to enable Blood's built-in `std.os.Libc` for `TCP_NODELAY` and `watch.next_batch`.)

</details>

---

## Agent Integrations

`spoor` ships embedded offline templates, intelligent `PreToolUse` redirection (only in indexed repos or repos with ≥2,000 examinable files), advisory pre-edit fan-out warnings (15+ files, never blocks), and non-mutating `SessionStart` daemon warm-up / `<250`-token hot map / index hints.

| Agent | MCP (7 tools) | Skill | Rules | `PreToolUse` Redirect & Guardrail | `SessionStart` | Native Bundle |
|---|:---:|:---:|:---:|---|---|---|
| **Claude Code** | `~/.claude.json` (`.mcp.json`) | `~/.claude/skills/spoor/` | `~/.claude/rules/spoor.md` | `Grep`, `Bash`, `Edit\|MultiEdit` (advisory) | Warm / hot map / hint | `.claude-plugin/`, `.mcp.json`, `hooks/hooks.json` |
| **Antigravity** | `mcp_config.json` | Plugin skill | `rules/AGENTS.md` | `run_command`, `grep_search`, `replace_file_content` (advisory) | `injectSteps` + hot map | `integrations/antigravity/` (root `hooks.json`) |
| **Codex** | `config.toml` | `~/.codex/skills/spoor/` | `AGENTS.md` block | `Bash`, `apply_patch` (advisory) | Warm / hot map / hint | `.codex-plugin/`, `.agents/plugins/`, `hooks/codex-hooks.json` |
| **OpenCode** | `opencode.json(c)` (auto V2/V1) | `skills/spoor/` | Skill + MCP instructions | `tool.execute.before` (JS, advisory edit) | `session.created` | `integrations/opencode/` (`index.js`, zero deps) |
| **Grok Build** *(TUI + Desktop)* | `config.toml` (+ `~/.cursor/mcp.json`) | `~/.grok/skills/spoor/` | `spoor.md` (+ `.mdc`) | `Bash\|Grep\|Edit\|edit_file` (dedup guard) | Silent warm (TUI) | `.cursor-plugin/`, `plugin.json`, `mcp.json` |
| **Hermes Agent** | `config.yaml` | `$HERMES_HOME/skills/spoor/` | Project `AGENTS.md` block | `pre_tool_call` (Python, advisory edit) | `on_session_start` | `integrations/hermes/` (`__init__.py`, stdlib only) |

```sh
spoor setup                                 # auto-detect & configure installed agents
spoor doctor                                # verify binary, daemon, and recorded configs
claude plugin marketplace add Zozi96/spoor && claude plugin install spoor@spoor
codex plugin marketplace add Zozi96/spoor && codex plugin add spoor@spoor
npx skills add Zozi96/spoor
```

- **[Capability matrix & overview](docs/integrations/README.md)**
- **[Agent-delegated setup prompt](docs/integrations/agent-setup.md)**
- **[Manual step-by-step setup guide](docs/integrations/manual-setup.md)**
- **[ADR-0003: agent integrations architecture](docs/adr/0003-agent-integrations.md)**
- **[Claude Code evaluation suite](evals/README.md)** (`.claude-plugin/plugin.json` + `claude plugin eval`)

---

<a id="benchmarks"></a>

## Benchmarks

<p align="center">
  <img src="docs/assets/benchmarks-chart.svg" alt="spoor benchmark highlights" width="100%">
</p>

Measured **2026-12-24** on Linux x86-64. Full methodology, **v0.2.0 §6 agent benchmarks**, and reproduction scripts: **[BENCHMARKS.md](BENCHMARKS.md)**.

- **v0.2.0 agent benchmarks (§6, Blood 0.0.22):** definition recall in the first page is **98–100%** (ranked) vs **21–60%** (walk) on Django Python (500–2,000 tok) and **100% vs 0%** on the `synth51k` Rust overlay; `spoor explore QuerySet` runs in **503 tokens** (2,269 B MCP) vs `rg`'s 67,748 tokens; MCP 6-task eval passes **6/6** in 11,619 B (vs CodeGraph 1.6.7's 5/6 in 30,305 B); index size delta **+0.0%**, 10/10 3-way parity, idle daemon `VmRSS` **+844 kB**, and all 10 `search -l` queries within ±5% (or faster) vs `v0.1.0`.
- **Raw search speed (historical `bloodgrep` 0.1.2 / Blood 0.0.21, median of 7, `-l` mode):** `spoor-daemon` beats `tgrep-serve` across every query on both corpora (**1.5×–15.3× faster**), and `spoor-disk` (`--no-daemon`) beats `tgrep-disk` across every query (**2.3×–15.0× faster**).
- Cold **Index** build is **935 ms** vs tgrep's **5,964 ms** on 51k files (**6.1 MB** vs **133.9 MB**, **22.0× smaller**) and **401 ms** vs **2,131 ms** on Django (**7.2 MB** vs **43.0 MB**, **6.0× smaller**).
- Three-way parity across daemon, `--no-daemon`, and `--scan` has zero divergences (**11/11 queries**). On Django Q4, the only difference vs `rg`/`tgrep` is spoor's default `*.min.*` noise filter (see [BENCHMARKS.md](BENCHMARKS.md)).

<details>
<summary><strong>View full benchmark tables (synthetic 51k corpus &amp; real Django clone)</strong></summary>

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

---

<a id="architecture"></a>

## Architecture

<p align="center">
  <img src="docs/assets/architecture.svg" alt="spoor architecture" width="100%">
</p>

- **Index = facts, never verdicts.** `<repo>/.spoor/` holds `base.bgi` and `delta.bgi` and only provides **Nomination**. Every reported match is verified in parallel against live file content with SIMD fast paths and a linear-time regex engine. Add `.spoor/` to your project's `.gitignore` — it is a rebuildable cache, not source.
- **0 ms daemon freshness.** In daemon mode, every **Query** drains queued `pkg/watch` events synchronously, auto-persists dirty overlays to `delta.bgi`, and compacts into a fresh `base.bgi` when stale IDs exceed **15%** or overlay files exceed **2,000**. Pass `--no-daemon` to read `mmap` segments directly without walking, or `--fresh` for a parallel walk+stat sweep.
- **Declared degradation, never silent.** Whenever a valid **Index** exists (including in a parent directory), `search` uses it regardless of repo size. When no **Index** exists below 2,000 examinable files, when broadened filters (`--hidden`, `--no-ignore`, `--include-noise`) exceed index scope, or when a **Query** has no **Required Text** (3+ literal bytes in every alternative), `spoor` degrades transparently and explains why on `stderr`. (When indexed, even literal-less patterns like `[0-9]{4}` skip walking the filesystem and **Scan** live indexed files straight from RAM cache or the `--no-daemon` file list.)
- **Scoped, version-bound indexes.** An **Index** only serves the folder and format version it was built with: after moving, copying, or upgrading, `search` falls back to **Scan** and says so until the next `spoor index` rebuilds it.

---

<a id="usage"></a>

## Usage

```sh
spoor index <repo> [--rebuild] [--no-daemon]  # build or incrementally update the index
spoor search <pattern> <repo>
spoor search <pattern> <repo> -l              # plain path per line, early exit
spoor search <pattern> <repo> --json --budget 4000
spoor search -F 'fn main(' <repo> --scan      # force a plain parallel scan
spoor search <pattern> <repo> --no-daemon     # read mmap base.bgi + delta.bgi directly
spoor search <pattern> <repo> --fresh         # force parallel walk+stat freshness check
spoor def <name> [path] | --outline <file>    # definitions at query time (0 index bytes)
spoor refs|callers|callees <name> [path]      # classified refs & approx callers/callees
spoor explore <name> [path]                   # defs + callers + callees + refs (1,000 tok)
spoor status <repo>                           # index state + pending changes + daemon status
spoor drop <repo>                             # detach from daemon and delete the index
spoor daemon start [--cache-mb N] | stop | status
spoor setup [--agent LIST|all] [--scope user|project] [--dir PATH] [--dry-run] [--remove]
spoor doctor [--agent LIST|all] [--scope user|project] [--dir PATH]
spoor hook <pre-tool|session-start> [--agent NAME]
spoor uninstall [--keep-integrations] [--dry-run] [--yes]
spoor mcp [--timeout 30]                      # MCP server on stdio (7 tools)
```

<a id="mcp"></a>

### MCP

Point any MCP host at the binary:

```json
{ "mcpServers": { "spoor": { "command": "spoor", "args": ["mcp"] } } }
```

The server sets `initialize.instructions` and exposes seven annotated tools:

| Tool | Annotations | Description |
|---|---|---|
| **`search_code`** | `read-only` | Full CLI parity (`pattern`, `path`, `fixed`, `ignore_case`, `word`, `budget`, `max_per_file`, `max_files`, `max_line_chars`, `files_only`, `files_with_matches`, `hidden`, `no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`, `json`), plus `cursor`, `order` and `overview`. Results are ranked, and an empty one is explained (see [Empty results](#empty-results)). Linear-time DFA queries run through the global daemon for low-latency RAM execution; potentially expensive PikeVM queries only nominate candidate paths from the daemon and verify inside the killable `mcp-worker` subprocess so `--timeout` aborts cleanly. When a search cannot use the index, a second text block explains why. |
| **`find_symbol`** | `read-only` | Finds where a plain name is defined at query time (0 index bytes; Tier 1: Python, Go, Rust, Ruby, PHP, JS/TS, Kotlin, Swift, Blood, PowerShell, Shell, C#, C, C++; Tier 2 marked low confidence), or lists every definition in one file with `outline: true`. Emits `spoor.symbols/v1` with `json: true`. |
| **`find_references`** | `read-only` | Classified references (`mode: "refs"`), approximate callers grouped by enclosing function (`"callers"`), or approximate body callees (`"callees"`) at query time (0 index bytes), always disclosing name ambiguity. Emits `spoor.refs/v1` with `json: true`. |
| **`explore`** | `read-only` | One-call symbol exploration (default 1,000 tokens / 4,000 B): combines definitions, callable callees, approximate callers, and key references in one pass with 0 index bytes and explicit ambiguity/omission counts. Emits `spoor.explore/v1` with `json: true`. |
| **`index_repo`** | `idempotent` | Builds or updates `<repo>/.spoor/` and notifies the daemon (minimum `60 s` timeout). |
| **`index_status`** | `read-only` | Inspects **Index** state, pending changes, and daemon status. |
| **`drop_index`** | `destructive`, `idempotent` | Detaches from the daemon and deletes `<repo>/.spoor/`. |

A search that takes longer than **10 seconds** is stopped and returned as a tool error without results, so one slow pattern cannot block the server. For very large repositories, raise the limit with `"args": ["mcp", "--timeout", "30"]` (whole seconds). `spoor search` has no timeout limit.

<details>
<summary><strong>Full search options, exit codes, daemon env vars, text safety &amp; uninstall</strong></summary>

<br>

#### Search options

- `-i`, `--ignore-case` — match without regard to case (Unicode-aware).
- `-F`, `--fixed-strings` — the pattern is a literal string, not a regex.
- `-w`, `--word-regexp` — the match must be a whole word.
- `--budget N` (alias `--max-tokens N`) — token **Budget** for the rendered output (default `2000`; `0` = unlimited).
- `--max-per-file N` — matching lines kept per file (default `5`; `0` = all).
- `--max-files N` — files shown at most (default `30`; `0` = unlimited).
- `--max-line-chars N` — clip longer lines around the match (default `180`; `0` = never).
- `--include-noise` — also search files excluded by the noise filter (lockfiles, generated files, `node_modules`, …).
- `--hidden` — also walk hidden files and folders.
- `--no-ignore` — do not apply `.gitignore` rules.
- `--json` — emit versioned JSON instead of text (`"schema": "spoor.search/v1"`, see below), best matches first.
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
- `--index` — use the **Index** even below the 2,000-file threshold.
- `--no-daemon` — bypass the global daemon and read `base.bgi` + `delta.bgi` directly via `mmap`.
- `--fresh` — force a parallel walk+stat freshness check against disk.

`--scan` and `--index` conflict: passing both is a usage error (exit `2`).

#### Ranked pages

`--json`, MCP `search_code`, and text with `--order ranked` spend the **Budget** on the most useful matches: definitions, then other code, then docs, tests, and vendored or generated files; within each, rare terms, short paths and recently changed files first. Repeated identical lines come after everything new. The order is the same with the daemon, `--no-daemon` and `--scan`. What does not fit is counted, and `next` (in text, `next cursor: …`) continues right after it. Cursors hold no state on either side; if files changed in between, the page says so (`cursor_drift`).

In JSON, each match has an `id` (`<path>#L<line>`). Optional keys appear only when they say something: `next`, `rollup` (`by_dir`, `by_ext`, `top_files`, each group with its own `cursor`), `repeats`, `earlier_matches`, `uncollected_matches` (counted, but past the lines kept per file; raise `--max-per-file`), and `cursor_drift`. Within `v1`, keys are only ever added. Details: [ADR-0005](docs/adr/0005-agent-output-contract-and-ranking.md).

#### Session memory

In MCP, the daemon remembers which lines each session was sent. Lines that are proven unchanged come back as references, and their part of the **Budget** goes to new ones:

```
[in context: src/auth.rs:40-41,68, unchanged]
src/login.rs (1 matches)
  L12: let token = parse_token(raw);
```

- **`seen`** is `refs` (default), `delta` (known lines are only counted, in `session`) or `full` (everything again). `SPOOR_SEEN` sets the default for an MCP server; `full` turns this off.
- **Changed files are flagged:** `changed_since_sent` in JSON, `changed since it was sent` in text.
- **Unchanged is proven or not said.** The daemon must have watched the file without a gap, and its status on disk must be the same. After a restart, an overflow or a rebuild, or without the daemon, everything is sent again.
- **A session** is one MCP server process, or the name in `SPOOR_SESSION` or in the argument `session`. Subagents that share a server need a `session` name of their own.
- **On the CLI** nothing is held back unless you pass `--json --session NAME`. Text output always shows everything.

Details and limits: [ADR-0005 §11](docs/adr/0005-agent-output-contract-and-ranking.md#11-session-memory-v02-c2).

#### Empty results

A search that finds nothing says why, with counts from that search:

```
$ spoor search get_user_name .
spoor: nothing in 3 text files; not searched: 4 by ignore rules (--no-ignore), 2 hidden (--hidden), 2 as noise (--include-noise), 2 binary
spoor: did you mean: getUserName (3 matches in 2 files)
```

- **In JSON**, `diagnostics` has the `route` (`index` or `scan`, with `why`), the state of the `index` (`none`, `unused`, `current`, `live` with the daemon, `unchecked`, or `stale` with the numbers in `behind`), and `skipped` with `ignored`, `hidden`, `noise`, `binary`, `unreadable` and `outside_path`. Only counts above zero appear, and a file can count for several reasons. MCP text has the same as notes; the CLI prints them to stderr, so stdout is unchanged.
- **`suggestions`** are names from the searched files that differ in case (`case`) or in how the words are joined (`style`: `get_user_name`, `getUserName`), or that resemble the one you typed (`similar`). Each was looked up the same way as your pattern, and its `matches` and `files` are what searching for it gives. At most 5; none if nothing is close enough. A name found only once or twice gets its other spellings too.
- **Time:** an explanation takes at most about 2 seconds. What there was no time for is left out, and `partial` says so.

#### Output safety & Unicode

Text output that leaves something out says how much in its last line (also with `--files-only`); `-l` / `--files-with-matches` omits counts, `scope:`, and the omitted notice. In text mode, control characters other than tabs are escaped as `\u{a}`, and a file name that starts like another output line gets a `./` prefix so neither names nor matched lines can spoof output; `--json` carries both verbatim. Regex and `-F` searches share one engine, so `-i` and `-w` follow Unicode in both (`-F -i año` finds `AÑO`).

#### Exit codes

- `search`: `0` when matched, `1` when nothing matched, `2` on usage errors or refused patterns. A missing search path prints `no folder at …` on `stderr` and exits `2` — with `--json` too (no JSON emitted).
- `status`: `1` when no usable **Index** exists.
- `daemon status`: `1` when the daemon is not running.
- `index` / `drop`: `1` on failure. `drop` is idempotent: dropping a repo without an **Index** prints `no index present for …` and exits `0`.
- `uninstall`: `1` on failure or cancellation.

#### Daemon environment variables

`spoor daemon` manages the single per-user daemon (runtime dir via `SPOOR_RUNTIME_DIR` or the OS user runtime/cache dir with `0700` / `0600` permissions; loopback `127.0.0.1` TCP with a 256-bit auth token):

- `SPOOR_CACHE_MB` (default `256`) — shared LRU RAM cache cap (files > `4 MiB` are not cached).
- `SPOOR_REPO_IDLE_S` (default `1800`) — idle repo detach timeout.
- `SPOOR_DAEMON_IDLE_S` (default `900`) — idle daemon self-exit timeout with zero attached repos.

#### Uninstall

`spoor uninstall` removes the running binary, verified symlinks or hardlinks pointing to it found via `argv[0]`, `PATH`, or `~/.local/bin`, and (unless `--keep-integrations` is passed) only the agent integration entries recorded by `spoor setup`. It prompts on a terminal (requiring `--yes` non-interactively), supports `--dry-run`, and leaves repository `.spoor/` indexes and source files untouched.

</details>

---

## Built with Blood

spoor is a personal project by [Zozi](https://github.com/Zozi96), designed and written by one person, and it is implemented **100% in [Blood](https://github.com/anomalyco/blood)**, the pre-alpha systems language from Anomaly ([blood-lang.org](https://blood-lang.org)): the index, the daemon, the MCP server, and all six agent integrations are Blood code, with no custom C or Rust. Blood is **pre-alpha** and changes fast, so spoor pins Blood **0.0.22** exactly; if you build from source, expect the pin to matter. The full documentation site lives at **[zozi96.github.io/spoor](https://zozi96.github.io/spoor/)**.

**Contributions and feedback are welcome.** Try it with your agent, open an [issue](https://github.com/Zozi96/spoor/issues) when something confuses it (or you), or send a PR: [CONTRIBUTING.md](CONTRIBUTING.md) covers building with the pinned Blood and running the test harnesses.

## Documentation & License

| Document | Purpose |
|---|---|
| **[Documentation site](https://zozi96.github.io/spoor/)** | Install, commands, architecture, MCP, integrations, benchmarks, and FAQ |
| **[BENCHMARKS.md](BENCHMARKS.md)** | Full methodology, parity checks, historical SQLite comparison, and reproduction scripts |
| **[GLOSSARY.md](GLOSSARY.md)** | Domain vocabulary (**Query**, **Required Text**, **Index**, **Nomination**, **Scan**, **Budget**) |
| **[docs/integrations/README.md](docs/integrations/README.md)** | Capability matrix, hook policy, agent-delegated & manual setup guides |
| **[ADR-0001](docs/adr/0001-modular-layout.md)** | Modular layout and acyclic package boundaries |
| **[ADR-0002](docs/adr/0002-binary-index-and-global-daemon.md)** | Binary `mmap` index (`base.bgi` + `delta.bgi`) and global per-user daemon |
| **[ADR-0003](docs/adr/0003-agent-integrations.md)** | Multi-agent integration architecture, offline templates, and reversible state |
| **[evals/README.md](evals/README.md)** | Claude Code skill evaluation suite |

**License:** MIT — see [LICENSE](LICENSE).
