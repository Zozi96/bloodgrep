<div align="center">

<img src="docs/assets/bloodgrep.svg" alt="bloodgrep" width="460">

<p><strong>Indexed code search built for coding agents, written in <a href="https://github.com/anomalyco/blood">Blood</a>.</strong></p>

<p>
  <a href="#install"><img src="https://img.shields.io/badge/version-0.2.1-dc1f3a?style=flat-square" alt="version 0.2.1"></a>
  <a href="https://github.com/anomalyco/blood"><img src="https://img.shields.io/badge/Blood-0.0.22%20pre--alpha-d97706?style=flat-square" alt="Blood 0.0.22 pre-alpha"></a>
  <a href="#mcp"><img src="https://img.shields.io/badge/MCP-4%20tools-06b6d4?style=flat-square" alt="MCP 4 tools"></a>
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
  <a href="https://zozi96.github.io/bloodgrep/"><strong>Docs Site</strong></a>
</p>

</div>

---

<a id="status--current-limits"></a>

> [!WARNING]
> **Read before adopting — Blood status & current limits**
>
> - **Blood `0.0.22` is pre-alpha:** `bloodgrep` is written 100% in [Blood](https://github.com/anomalyco/blood), a young pre-alpha language whose compiler and standard library evolve rapidly. `bloodgrep` pins Blood **0.0.22** strictly; newer Blood releases may break source builds until updated. Use the prebuilt binary installer below if you do not plan to build from source.
> - **Platform & CI coverage:** Prebuilt binaries and CI cover **Linux x86-64 / arm64** and **macOS arm64** (no Intel macOS release). **Windows** uses portable Blood `0.0.22` APIs (`mmap_ro_fd`, loopback TCP, `pkg/watch`, detached spawn) but has **no prebuilt binary and is untested in CI**.
> - **Line-based text search (not AST or a full `rg` replacement):** No `--symbols` annotations yet, no context lines (`-A`/`-B`/`-C`), no glob/type filters (`-g`/`--glob`, `-t`/`--type`), no multiline (`-U`), and no PCRE lookaround/backreferences (regex cap `4,096 B`, `-F` literal cap `1 MiB`). Agent hooks automatically pass unsupported `grep`/`rg` commands through untouched.
> - **Index, freshness & cache boundaries:** Unindexed repos below **2,000 examinable files** **Scan** directly (once indexed, the **Index** is always used). Freshness relies on `mtime + size` — an edit that preserves both needs `bloodgrep index --rebuild`. Broadened filters (`--hidden`, `--no-ignore`, `--include-noise`) and queries without **Required Text** degrade explicitly on `stderr`. The daemon's LRU RAM cache skips individual files larger than **4 MiB**.
> - **Fast-moving agent schemas:** External coding-agent hook and plugin formats change quickly; run `bloodgrep doctor` anytime to verify installed integrations.

---

## Why bloodgrep?

Agents search code constantly and pay twice: in wall-clock time when every **Query** re-scans the whole tree, and in context window when matches arrive unbounded.

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Compact Binary <code>mmap</code> Index</strong><br><br>
      Stores <code>base.bgi</code> + <code>delta.bgi</code> under <code>&lt;repo&gt;/.bloodgrep/</code> with 257-entry trigram fanout, dense bitsets, and delta-varints. Uses <strong>Nomination</strong> only — it rules files out and never decides matches. <strong>6.1 MB</strong> vs tgrep's 133.9 MB on 51k files.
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
      <code>bloodgrep mcp</code> exposes 4 annotated tools with <code>initialize.instructions</code> and a killable worker timeout. <code>setup</code>, <code>doctor</code>, and <code>hook</code> wire 6 coding agents offline from one binary with reversible state tracking.
    </td>
  </tr>
</table>

---

## Install

Install the prebuilt binary without cloning the repository (no Blood or Clang required):

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
```

This downloads the latest release for **macOS arm64**, **Linux x86-64**, or **Linux arm64**, verifies its SHA-256 checksum against `SHA256SUMS.txt`, and installs `bloodgrep` to `~/.local/bin/bloodgrep`.

> [!TIP]
> `install.sh` automatically runs `bloodgrep setup` for any detected agents after verifying the binary. Pass `--no-setup` (or set `BLOODGREP_NO_SETUP=1`) to install only the binary.

Customize the version, destination, or setup behavior with flags or environment variables:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh -s -- --version 0.2.1 --dir /usr/local/bin --no-setup
# or: BLOODGREP_VERSION=0.2.1 BLOODGREP_INSTALL_DIR=/usr/local/bin BLOODGREP_NO_SETUP=1
```

<details>
<summary><strong>Build from source (requires pinned Blood 0.0.22 + Clang 16+)</strong></summary>

<br>

```sh
git clone https://github.com/Zozi96/bloodgrep.git && cd bloodgrep
./build.sh            # produces ./bloodgrep
```

There are no custom C or Rust files: the regex engine, directory walker, and cross-platform filesystem watcher are Blood packages pinned in `package.lock`. (`package.blood` declares `setsockopt` solely to enable Blood's built-in `std.os.Libc` for `TCP_NODELAY` and `watch.next_batch`.)

</details>

---

## Agent Integrations

`bloodgrep` ships embedded offline templates, intelligent `PreToolUse` redirection (only in indexed repos or repos with ≥2,000 examinable files), and non-mutating `SessionStart` daemon warm-up / index hints.

| Agent | MCP (4 tools) | Skill | Rules | `PreToolUse` Redirect | `SessionStart` | Native Bundle |
|---|:---:|:---:|:---:|---|---|---|
| **Claude Code** | `~/.claude.json` (`.mcp.json`) | `~/.claude/skills/bloodgrep/` | `~/.claude/rules/bloodgrep.md` | `Grep` + `Bash` | Warm / hint | `.claude-plugin/`, `.mcp.json`, `hooks/hooks.json` |
| **Antigravity** | `mcp_config.json` | Plugin skill | `rules/AGENTS.md` | `run_command` + `grep_search` | `injectSteps` | `integrations/antigravity/` (root `hooks.json`) |
| **Codex** | `config.toml` | `~/.codex/skills/bloodgrep/` | `AGENTS.md` block | `Bash` | Warm / hint | `.codex-plugin/`, `.agents/plugins/`, `hooks/codex-hooks.json` |
| **OpenCode** | `opencode.json(c)` (auto V2/V1) | `skills/bloodgrep/` | Skill + MCP instructions | `tool.execute.before` (JS) | `session.created` | `integrations/opencode/` (`index.js`, zero deps) |
| **Grok Build** *(TUI + Desktop)* | `config.toml` (+ `~/.cursor/mcp.json`) | `~/.grok/skills/bloodgrep/` | `bloodgrep.md` (+ `.mdc`) | `Bash\|Grep` (dedup guard) | Silent warm (TUI) | `.cursor-plugin/`, `plugin.json`, `mcp.json` |
| **Hermes Agent** | `config.yaml` | `$HERMES_HOME/skills/bloodgrep/` | Project `AGENTS.md` block | `pre_tool_call` (Python) | `on_session_start` | `integrations/hermes/` (`__init__.py`, stdlib only) |

```sh
bloodgrep setup                                 # auto-detect & configure installed agents
bloodgrep doctor                                # verify binary, daemon, and recorded configs
claude plugin marketplace add Zozi96/bloodgrep && claude plugin install bloodgrep@bloodgrep
codex plugin marketplace add Zozi96/bloodgrep && codex plugin add bloodgrep@bloodgrep
npx skills add Zozi96/bloodgrep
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
  <img src="docs/assets/benchmarks-chart.svg" alt="bloodgrep benchmark highlights" width="100%">
</p>

Measured **2026-12-24** on Linux x86-64, median of 7 runs (1 warmup), warm cache, `-l` mode, default `256 MiB` daemon LRU cache, against **ripgrep 14.1.0**, **GNU grep 3.11**, **git 2.56.1**, and **tgrep 1.3.3** (`microsoft/tgrep`). Full methodology and reproduction scripts: **[BENCHMARKS.md](BENCHMARKS.md)**.

- `bloodgrep-daemon` beats `tgrep-serve` across every query on both corpora (**1.5×–15.3× faster**), and `bloodgrep-disk` (`--no-daemon`) beats `tgrep-disk` across every query (**2.3×–15.0× faster**).
- Cold **Index** build is **935 ms** vs tgrep's **5,964 ms** on 51k files (**6.1 MB** vs **133.9 MB**, **22.0× smaller**) and **401 ms** vs **2,131 ms** on Django (**7.2 MB** vs **43.0 MB**, **6.0× smaller**).
- Three-way parity across daemon, `--no-daemon`, and `--scan` has zero divergences (**11/11 queries**). On Django Q4, the only difference vs `rg`/`tgrep` is bloodgrep's default `*.min.*` noise filter (see [BENCHMARKS.md](BENCHMARKS.md)).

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
  <img src="docs/assets/architecture.svg" alt="bloodgrep architecture" width="100%">
</p>

- **Index = facts, never verdicts.** `<repo>/.bloodgrep/` holds `base.bgi` and `delta.bgi` and only provides **Nomination**. Every reported match is verified in parallel against live file content with SIMD fast paths and a linear-time regex engine. Add `.bloodgrep/` to your project's `.gitignore` — it is a rebuildable cache, not source.
- **0 ms daemon freshness.** In daemon mode, every **Query** drains queued `pkg/watch` events synchronously, auto-persists dirty overlays to `delta.bgi`, and compacts into a fresh `base.bgi` when stale IDs exceed **15%** or overlay files exceed **2,000**. Pass `--no-daemon` to read `mmap` segments directly without walking, or `--fresh` for a parallel walk+stat sweep.
- **Declared degradation, never silent.** Whenever a valid **Index** exists (including in a parent directory), `search` uses it regardless of repo size. When no **Index** exists below 2,000 examinable files, when broadened filters (`--hidden`, `--no-ignore`, `--include-noise`) exceed index scope, or when a **Query** has no **Required Text** (3+ literal bytes in every alternative), `bloodgrep` degrades transparently and explains why on `stderr`. (When indexed, even literal-less patterns like `[0-9]{4}` skip walking the filesystem and **Scan** live indexed files straight from RAM cache or the `--no-daemon` file list.)
- **Scoped, version-bound indexes.** An **Index** only serves the folder and format version it was built with: after moving, copying, or upgrading, `search` falls back to **Scan** and says so until the next `bloodgrep index` rebuilds it.

---

<a id="usage"></a>

## Usage

```sh
bloodgrep index <repo> [--rebuild] [--no-daemon]  # build or incrementally update the index
bloodgrep search <pattern> <repo>
bloodgrep search <pattern> <repo> -l              # plain path per line, early exit
bloodgrep search <pattern> <repo> --json --budget 4000
bloodgrep search -F 'fn main(' <repo> --scan      # force a plain parallel scan
bloodgrep search <pattern> <repo> --no-daemon     # read mmap base.bgi + delta.bgi directly
bloodgrep search <pattern> <repo> --fresh         # force parallel walk+stat freshness check
bloodgrep status <repo>                           # index state + pending changes + daemon status
bloodgrep drop <repo>                             # detach from daemon and delete the index
bloodgrep daemon start [--cache-mb N] | stop | status
bloodgrep setup [--agent LIST|all] [--scope user|project] [--dir PATH] [--dry-run] [--remove]
bloodgrep doctor [--agent LIST|all] [--scope user|project] [--dir PATH]
bloodgrep hook <pre-tool|session-start> [--agent NAME]
bloodgrep uninstall [--keep-integrations] [--dry-run] [--yes]
bloodgrep mcp [--timeout 30]                      # MCP server on stdio (4 tools)
```

<a id="mcp"></a>

### MCP

Point any MCP host at the binary:

```json
{ "mcpServers": { "bloodgrep": { "command": "bloodgrep", "args": ["mcp"] } } }
```

The server sets `initialize.instructions` and exposes four annotated tools:

| Tool | Annotations | Description |
|---|---|---|
| **`search_code`** | `read-only` | Full CLI parity (`pattern`, `path`, `fixed`, `ignore_case`, `word`, `budget`, `max_per_file`, `max_files`, `max_line_chars`, `files_only`, `files_with_matches`, `hidden`, `no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`, `json`). Linear-time DFA queries run through the global daemon for low-latency RAM execution; potentially expensive PikeVM queries only nominate candidate paths from the daemon and verify inside the killable `mcp-worker` subprocess so `--timeout` aborts cleanly. When a search cannot use the index, a second text block explains why. |
| **`index_repo`** | `idempotent` | Builds or updates `<repo>/.bloodgrep/` and notifies the daemon (minimum `60 s` timeout). |
| **`index_status`** | `read-only` | Inspects **Index** state, pending changes, and daemon status. |
| **`drop_index`** | `destructive`, `idempotent` | Detaches from the daemon and deletes `<repo>/.bloodgrep/`. |

A search that takes longer than **10 seconds** is stopped and returned as a tool error without results, so one slow pattern cannot block the server. For very large repositories, raise the limit with `"args": ["mcp", "--timeout", "30"]` (whole seconds). `bloodgrep search` has no timeout limit.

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
- `--json` — emit stable JSON instead of text.
- `--files-only` — print only paths and match counts of matching files.
- `-l`, `--files-with-matches` — print plain matching file paths only (early exit on first match; no counts, `scope:`, or omitted notice).
- `--scan` — never use the **Index**; read every file in parallel.
- `--index` — use the **Index** even below the 2,000-file threshold.
- `--no-daemon` — bypass the global daemon and read `base.bgi` + `delta.bgi` directly via `mmap`.
- `--fresh` — force a parallel walk+stat freshness check against disk.

`--scan` and `--index` conflict: passing both is a usage error (exit `2`).

#### Output safety & Unicode

Text output that leaves something out says how much in its last line (also with `--files-only`); `-l` / `--files-with-matches` omits counts, `scope:`, and the omitted notice. In text mode, control characters other than tabs are escaped as `\u{a}`, and a file name that starts like another output line gets a `./` prefix so neither names nor matched lines can spoof output; `--json` carries both verbatim. Regex and `-F` searches share one engine, so `-i` and `-w` follow Unicode in both (`-F -i año` finds `AÑO`).

#### Exit codes

- `search`: `0` when matched, `1` when nothing matched, `2` on usage errors or refused patterns. A missing search path prints `no folder at …` on `stderr` and exits `2` — with `--json` too (no JSON emitted).
- `status`: `1` when no usable **Index** exists.
- `daemon status`: `1` when the daemon is not running.
- `index` / `drop`: `1` on failure. `drop` is idempotent: dropping a repo without an **Index** prints `no index present for …` and exits `0`.
- `uninstall`: `1` on failure or cancellation.

#### Daemon environment variables

`bloodgrep daemon` manages the single per-user daemon (runtime dir via `BLOODGREP_RUNTIME_DIR` or the OS user runtime/cache dir with `0700` / `0600` permissions; loopback `127.0.0.1` TCP with a 256-bit auth token):

- `BLOODGREP_CACHE_MB` (default `256`) — shared LRU RAM cache cap (files > `4 MiB` are not cached).
- `BLOODGREP_REPO_IDLE_S` (default `1800`) — idle repo detach timeout.
- `BLOODGREP_DAEMON_IDLE_S` (default `900`) — idle daemon self-exit timeout with zero attached repos.

#### Uninstall

`bloodgrep uninstall` removes the running binary, verified symlinks or hardlinks pointing to it found via `argv[0]`, `PATH`, or `~/.local/bin`, and (unless `--keep-integrations` is passed) only the agent integration entries recorded by `bloodgrep setup`. It prompts on a terminal (requiring `--yes` non-interactively), supports `--dry-run`, and leaves repository `.bloodgrep/` indexes and source files untouched.

</details>

---

## Built with Blood

bloodgrep is a personal project by [Zozi](https://github.com/Zozi96), designed and written by one person, and it is implemented **100% in [Blood](https://github.com/anomalyco/blood)**, the pre-alpha systems language from Anomaly ([blood-lang.org](https://blood-lang.org)): the index, the daemon, the MCP server, and all six agent integrations are Blood code, with no custom C or Rust. Blood is **pre-alpha** and changes fast, so bloodgrep pins Blood **0.0.22** exactly; if you build from source, expect the pin to matter. The full documentation site lives at **[zozi96.github.io/bloodgrep](https://zozi96.github.io/bloodgrep/)**.

**Contributions and feedback are welcome.** Try it with your agent, open an [issue](https://github.com/Zozi96/bloodgrep/issues) when something confuses it (or you), or send a PR: [CONTRIBUTING.md](CONTRIBUTING.md) covers building with the pinned Blood and running the test harnesses.

## Documentation & License

| Document | Purpose |
|---|---|
| **[Documentation site](https://zozi96.github.io/bloodgrep/)** | Install, commands, architecture, MCP, integrations, benchmarks, and FAQ |
| **[BENCHMARKS.md](BENCHMARKS.md)** | Full methodology, parity checks, historical SQLite comparison, and reproduction scripts |
| **[GLOSSARY.md](GLOSSARY.md)** | Domain vocabulary (**Query**, **Required Text**, **Index**, **Nomination**, **Scan**, **Budget**) |
| **[docs/integrations/README.md](docs/integrations/README.md)** | Capability matrix, hook policy, agent-delegated & manual setup guides |
| **[ADR-0001](docs/adr/0001-modular-layout.md)** | Modular layout and acyclic package boundaries |
| **[ADR-0002](docs/adr/0002-binary-index-and-global-daemon.md)** | Binary `mmap` index (`base.bgi` + `delta.bgi`) and global per-user daemon |
| **[ADR-0003](docs/adr/0003-agent-integrations.md)** | Multi-agent integration architecture, offline templates, and reversible state |
| **[evals/README.md](evals/README.md)** | Claude Code skill evaluation suite |

**License:** MIT — see [LICENSE](LICENSE).
