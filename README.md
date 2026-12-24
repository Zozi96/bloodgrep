<div align="center">

<img src="docs/assets/bloodgrep.svg" alt="bloodgrep" width="460">

**Indexed code search built for agents, written in [Blood](https://github.com/anomalyco/blood).**

</div>

Agents search code constantly, and they pay for it twice: in wall-clock
time when every query re-scans the whole tree, and in context window
when results arrive unbounded. bloodgrep attacks both:

- **A compact binary `mmap` trigram index** (`base.bgi` + `delta.bgi`,
  stored in `<repo>/.bloodgrep/`) nominates a small candidate set per
  query; matches are then verified in parallel with SIMD fast paths
  over current file content using a linear-time regex engine.
  The index stores facts (paths, mtimes, sizes, trigrams), never
  verdicts: a stale index can over-include, it does not hide a match
  (one kind of edit excepted, see "Honest limits").
- **A global per-user multi-repo daemon** (`bloodgrep daemon`) keeps
  `base.bgi` mapped, watches attached repos via `pkg/watch` with a
  synchronous 0 ms drain at query time, and shares a bounded 16-shard
  LRU file-content cache (default `256 MiB`) across repos.
- **Output shaped for context windows**: per-file match caps and a
  token budget measured over the rendered output (4 bytes per token,
  the formula used by Prometheus' core), so a search result is a
  bounded, predictable chunk of context — in text, plain `-l`, or
  stable JSON.
- **An MCP server and full agent integration suite**: `bloodgrep mcp`
  exposes `search_code` (full CLI parity), `index_repo`, `index_status`,
  and `drop_index` with MCP tool annotations and `initialize.instructions`;
  `bloodgrep setup`, `doctor`, and `hook` wire Claude Code, Antigravity,
  Codex, OpenCode, Grok Build, and Hermes Agent offline from one binary.

## Install

Install the prebuilt binary without cloning the repository (no Blood or
Clang required):

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
```

This downloads the latest release for macOS arm64, Linux x86-64, or
Linux arm64, verifies its SHA-256 checksum against `SHA256SUMS.txt`,
installs `bloodgrep` to `~/.local/bin/bloodgrep`, and automatically
runs `bloodgrep setup` for any detected agents (pass `--no-setup` or
`BLOODGREP_NO_SETUP=1` to install only the binary).

Customize the version, destination, or setup behavior with environment
variables or flags:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh -s -- --version 0.1.2 --dir /usr/local/bin --no-setup
# or: BLOODGREP_VERSION=0.1.2 BLOODGREP_INSTALL_DIR=/usr/local/bin BLOODGREP_NO_SETUP=1
```

### From source

Requires Blood **0.0.21** (pinned; see below) and Clang 16+.

```sh
git clone https://github.com/Zozi96/bloodgrep.git && cd bloodgrep
./build.sh            # produces ./bloodgrep
```

There are no custom C or Rust files: the regex engine, directory walker,
and cross-platform filesystem watcher are Blood packages pinned in
`package.lock`. (`package.blood` declares `setsockopt` solely to enable
Blood's built-in `std.os.Libc` for `TCP_NODELAY` and `watch.next_batch`.)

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

Whenever a valid index exists (including in a parent directory),
`search` uses it regardless of repo size — routing through the global
daemon by default (auto-starting it unless `--no-daemon`). When no
index exists below 2,000 examinable files, when broadened filters
(`--hidden`, `--no-ignore`, `--include-noise`) exceed index scope, or
when the pattern has no literal run of 3+ bytes guaranteed in every
alternative, it degrades transparently and says so on stderr —
degradation is always declared, never silent. (When indexed, even
literal-less patterns like `[0-9]{4}` skip walking the filesystem and
scan live indexed files directly from the daemon RAM cache or
`--no-daemon` file list.)

Text output that leaves something out says how much in its last line,
also with `--files-only`; `-l` / `--files-with-matches` prints plain
paths with early exit on the first match (no counts, `scope:` line, or
omitted notice). In text,
control characters other than tabs are shown as `\u{a}`, and a file name
that starts like another line of output gets a `./` in front, so neither
names nor matched lines can pass for output; `--json` has both exactly.
Regex and `-F` searches share one engine, so `-i` and `-w` follow
Unicode in both (`-F -i año` finds `AÑO`). Freshness needs no manual
re-indexing in daemon mode: every query drains queued `pkg/watch`
events synchronously (0 ms lag), auto-persisting dirty overlays to
`delta.bgi` and compacting when stale IDs exceed 15% or overlay files
exceed 2,000. `--no-daemon` reads `base.bgi` + `delta.bgi` directly
without walking; pass `--fresh` to force a parallel walk+stat sweep.
An index only serves the folder and format version it was built with:
after moving, copying or upgrading, search scans and says so until the
next `bloodgrep index` rebuilds it.

### Search options

- `-i`, `--ignore-case` — match without regard to case (Unicode-aware).
- `-F`, `--fixed-strings` — the pattern is a literal string, not a regex.
- `-w`, `--word-regexp` — the match must be a whole word.
- `--budget N` (alias `--max-tokens N`) — token budget for the rendered
  output (default 2000; 0 = unlimited).
- `--max-per-file N` — matching lines kept per file (default 5; 0 = all).
- `--max-files N` — files shown at most (default 30; 0 = unlimited).
- `--max-line-chars N` — clip longer lines around the match
  (default 180; 0 = never).
- `--include-noise` — also search the files the noise filter normally
  leaves out (lockfiles, generated files, `node_modules`, …).
- `--hidden` — also walk hidden files and folders.
- `--no-ignore` — do not apply `.gitignore` rules.
- `--json` — emit stable JSON instead of text.
- `--files-only` — print only the paths and match counts of the files
  that matched.
- `-l`, `--files-with-matches` — print plain matching file paths only
  (early exit on first match; no counts, `scope:`, or omitted notice).
- `--scan` — never use the index; read every file in parallel.
- `--index` — use the index even below the 2,000-file threshold.
- `--no-daemon` — bypass the global daemon and read `base.bgi` +
  `delta.bgi` directly via `mmap`.
- `--fresh` — force a parallel walk+stat freshness check against disk.

`--scan` and `--index` conflict: passing both is a usage error (exit 2).

Exit codes: `search` returns 0 when something matched, 1 when nothing
did, 2 on usage errors or a refused pattern. A `search` path that does
not exist is a usage error, not an empty result: it prints
`no folder at …` on stderr and returns 2 — with `--json` too, and no
JSON is emitted. `status` returns 1 when there is no index it can use,
`daemon status` returns 1 when the daemon is not running, `index` and
`drop` return 1 when they fail, and `uninstall` when it fails or is
cancelled. `drop` is idempotent: dropping a repo that has no index
prints `no index present for …` and returns 0.

`bloodgrep daemon` manages the single per-user daemon (runtime dir via
`BLOODGREP_RUNTIME_DIR`, or the OS user runtime/cache dir with `0700` /
`0600` permissions; loopback `127.0.0.1` TCP with a 256-bit auth token).
Environment variables: `BLOODGREP_CACHE_MB` (default `256`),
`BLOODGREP_REPO_IDLE_S` (default `1800`), `BLOODGREP_DAEMON_IDLE_S`
(default `900`).

`bloodgrep uninstall` removes the running binary, verified symlinks or
hardlinks pointing to it found via `argv[0]`, `PATH`, or `~/.local/bin`,
and (unless `--keep-integrations` is passed) only the agent integration
entries recorded by `bloodgrep setup`. It asks for confirmation on a
terminal (requiring `--yes` non-interactively), supports `--dry-run` to
preview, and leaves repository `.bloodgrep/` indexes and source files
untouched.

Add `.bloodgrep/` to your project's `.gitignore` — the index is a
rebuildable cache, not source.

### MCP

Point any MCP host at the binary:

```json
{ "mcpServers": { "bloodgrep": { "command": "bloodgrep", "args": ["mcp"] } } }
```

The server sets `initialize.instructions` and exposes four annotated
tools:

- **`search_code`** (read-only): full CLI parity (`pattern`, `path`,
  `fixed`, `ignore_case`, `word`, `budget`, `max_per_file`, `max_files`,
  `max_line_chars`, `files_only`, `files_with_matches`, `hidden`,
  `no_ignore`, `include_noise`, `scan`, `index`, `no_daemon`, `fresh`,
  `json`). Linear-time DFA queries run directly through the global daemon
  for low-latency RAM execution; potentially expensive PikeVM queries
  only nominate candidate paths from the daemon and verify inside the
  killable `mcp-worker` subprocess so `--timeout` always aborts cleanly.
  When a search could not use the index, a second text after the result
  says why.
- **`index_repo`** (idempotent, minimum 60 s timeout): builds or updates
  `<repo>/.bloodgrep/` and notifies the daemon.
- **`index_status`** (read-only): inspects index state, pending changes,
  and daemon status.
- **`drop_index`** (destructive, idempotent): detaches from the daemon
  and deletes `<repo>/.bloodgrep/`.

A search that takes longer than 10 seconds is stopped and comes back as
a tool error without results, so one slow pattern cannot block the
server. For very large repositories, raise the limit with
`"args": ["mcp", "--timeout", "30"]` (whole seconds). `bloodgrep search`
has no limit.

### Agent integrations

`bloodgrep` integrates natively with **Claude Code**, **Antigravity**,
**Codex**, **OpenCode**, **Grok Build** (TUI + Desktop App), and
**Hermes Agent** — with embedded offline templates, intelligent
`PreToolUse` redirection (only in indexed or 2,000+ file repos), and
non-mutating `SessionStart` daemon warm-up/index hints.

- **[Capability matrix & overview](docs/integrations/README.md)**
- **[Agent-delegated setup prompt](docs/integrations/agent-setup.md)**
- **[Manual step-by-step setup guide](docs/integrations/manual-setup.md)**
- **[ADR-0003: agent integrations architecture](docs/adr/0003-agent-integrations.md)**

Install natively via your agent's marketplace/manager or the
[skills CLI](https://github.com/vercel-labs/skills):

```sh
bloodgrep setup                                 # auto-detect & configure installed agents
bloodgrep doctor                                # verify binary, daemon, and configs
claude plugin marketplace add Zozi96/bloodgrep && claude plugin install bloodgrep@bloodgrep
codex plugin marketplace add Zozi96/bloodgrep && codex plugin add bloodgrep@bloodgrep
npx skills add Zozi96/bloodgrep
```

For evaluation with Claude Code, the repo ships a
`.claude-plugin/plugin.json` manifest and a `claude plugin eval` suite
under [`evals/`](evals/README.md).

## Benchmarks

Measured 2026-12-24 on Linux x86-64, median of 7 runs (1 warmup), warm
cache, `-l` mode, default `256 MiB` daemon LRU cache, against ripgrep
14.1.0, GNU grep 3.11, git 2.56.1, and tgrep 1.3.3
(`microsoft/tgrep`). Full methodology, parity notes, and reproduction
scripts: [BENCHMARKS.md](BENCHMARKS.md).

Generated corpus, 51,006 searchable files (ms):

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|
| `ZQX_NEEDLE_SYMBOL` (6 files) | 4.6 | **4.1** | 436.3 | 313.9 | 1,473.6 | 43.6 | 6.8 |
| `fn [a-z_]+_handler` (1,021 files) | **6.3** | 12.9 | 390.3 | 272.7 | 1,546.4 | 80.4 | 39.7 |
| `compute_total` (51,006 files) | **118.1** | 322.8 | 418.0 | 809.8 | 1,324.8 | 1,900.9 | 1,752.4 |
| `[0-9]{4}` (51,006 files) | **115.0** | 316.7 | 441.6 | 760.7 | 1,389.9 | 2,117.3 | 1,755.7 |
| `// def fake(` fixed (0 files) | 3.9 | **3.0** | 400.1 | 324.1 | 1,477.6 | 44.9 | 12.0 |

Real Django clone, 7,109 files / 5,670 examinable (ms):

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | git grep | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|
| `class QuerySet` (4 files) | **4.6** | 7.0 | 194.8 | 94.4 | 393.8 | 70.4 | 16.2 | 7.7 |
| `def [a-z_]+_handler` (37 files) | **5.9** | 8.6 | 188.8 | 87.1 | 424.0 | 299.7 | 23.1 | 10.0 |
| `from django` (2,300 files) | **10.7** | 27.5 | 206.3 | 117.3 | 391.0 | 80.3 | 177.4 | 72.5 |
| `[0-9]{4}` (2,766 files) | **14.3** | 48.5 | 199.6 | 124.9 | 389.5 | 205.4 | 646.9 | 98.1 |
| `def get` fixed (468 files) | **6.1** | 11.9 | 198.0 | 124.2 | 436.5 | 71.5 | 61.9 | 21.1 |

With the binary `mmap` index and global daemon, `bloodgrep-daemon` beats
`tgrep-serve` across every query on both corpora (1.5×–15.3× faster) and
`bloodgrep-disk` (`--no-daemon`) beats `tgrep-disk` across every query
(2.3×–15.0× faster). Cold index build is **935 ms** vs tgrep's
**5,964 ms** on 51k files (index size **6.1 MB** vs **133.9 MB**,
22.0× smaller) and **401 ms** vs **2,131 ms** on Django (**7.2 MB** vs
**43.0 MB**, 6.0× smaller). Three-way parity across daemon, `--no-daemon`,
and `--scan` has zero divergences (11/11 queries). On Django Q4, the only
difference vs `rg`/`tgrep` is bloodgrep's default `*.min.*` noise filter
(see [BENCHMARKS.md](BENCHMARKS.md)).

## Honest limits

- **Blood is pre-alpha.** bloodgrep pins Blood **0.0.21** exactly; a
  future Blood release may break the build until bloodgrep is updated.
- **Cross-platform support:** Linux x86-64/arm64 is benchmarked and
  tested; macOS and Windows use portable Blood 0.0.21 APIs (`mmap_ro_fd`,
  TCP loopback, `pkg/watch`, detached spawn) but are untested in CI on
  Windows.
- **No `--symbols` mode yet**: bloodgrep matches text lines, it does
  not annotate matches with enclosing symbols.
- **Small unindexed repos** (<2,000 files) scan directly unless indexed;
  once indexed, the index is always used.
- The fingerprint is mtime + size. A content change that preserves
  both is invisible to the index until a rebuild — the same trade-off
  every fingerprint-based tool makes.

## License

MIT — see LICENSE.
