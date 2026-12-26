# 0002: Compact binary mmap Index and global per-user daemon

- **Status:** Accepted
- **Date:** 2026-12-23
- **Extends:** [0001-modular-layout.md](0001-modular-layout.md)

## Context

Under Blood 0.0.19 with SQLite (`bsqlite`) and single-threaded scanning, `bloodgrep` trailed `microsoft/tgrep` heavily in both search latency and cold **Index** build time:

- Every indexed search ran a full walk+stat freshness sweep and opened SQLite, taking 166–639 ms on selective queries vs `tgrep-disk` 10–104 ms and `tgrep-serve` 5–62 ms.
- Cold **Index** build took 24.6 s (51k corpus) and 10.8 s (Django) vs `tgrep` 10.1 s and 2.7 s.
- `--scan` read files serially, trailing `rg` and GNU `grep` across every query.
- Queries with no usable **Required Text** (e.g. `[0-9]{4}`) always walked the filesystem even when an **Index** existed.

We want to match or beat both `tgrep-serve` and `tgrep-disk` (and accelerate `--scan` and cold builds) in 100% pure Blood upgraded to **0.0.21**, while preserving compact disk footprint, exact result parity, bounded **Budget** output, and killable MCP timeouts.

## Decision

### 1. Blood 0.0.21 and parallel SIMD search engine

Upgrade the pinned toolchain to Blood **0.0.21**, drop `bsqlite`, and add `watch` (`pkg/watch`).

- **Parallel search and stat:** Use `std.tasks.PoolTasks` for parallel `stat()` during indexing/reconciliation (`walked_parallel`) and parallel file verification during search (`carry_out`).
- **Zero-copy SIMD fast paths:** Classify buffers once (`FLAG_KNOWN`, `FLAG_BINARY`, `FLAG_ASCII`, `FLAG_UTF8`). Whole-buffer SIMD matching runs for safe **Query** patterns (falling back to line mode on `\r` boundaries or non-UTF-8 bytes so invalid UTF-8 decodes lossily to `U+FFFD`).
- **`-l` / `--files-with-matches`:** Early-exit on the first match per file and print plain paths without counts, `scope:` lines, or omitted notices; `--files-only` keeps its existing `path (N matches)` and **Budget**/scope contract.

### 2. Compact binary `mmap` Index (`base.bgi` + `delta.bgi`)

Replace SQLite with two immutable/append-style binary little-endian segment files under `<repo>/.bloodgrep/`:

- **`base.bgi` (`BGIDX001` ... `BGIEND01`):** 96-byte header (including `binary_count` for O(1) `ruled_out` calculation and `header_hash`), canonical repo root, 32-byte O(1) file records, UTF-8 path arena, 257-entry first-byte trigram fanout table, 16-byte trigram directory (bit 31 selects dense bitset vs delta-varint postings), and postings blob.
- **Parallel builder (`src/index/builder.blood`):** Extracts trigrams into 256 shards using a bitmap `TrigramSet` and AVX2 ASCII lowercasing, sorts each shard with 16-bit counting sort, and encodes dense bitsets or delta-varints.
- **`delta.bgi` (`BGDEL001` ... `BGDEND01`):** Bound to `base.header_hash`, holding tombstones, newly added/changed file records, and overlay postings. Compacts into a fresh `base.bgi` when stale IDs exceed 15% or overlay files exceed 2,000.
- **Parent-index discovery & exact scope:** `find_index_root` walks upward from subdirectories and filters **Nomination** results by `rel_prefix` with matching display formatting (`format_display`). When a valid **Index** exists, the 2,000-file floor is skipped; broadened filters (`--hidden`, `--no-ignore`, `--include-noise`) explicitly degrade to **Scan** on stderr.
- **Zero-walk disk mode (`--no-daemon`):** Maps `base.bgi` + `delta.bgi` via `std.sys.Fs.mmap_ro_fd` without walking (including `all_live_mmap` for no-literal queries); `--fresh` forces a parallel walk+stat freshness check.
- **Trust boundary:** `src/index/disk.blood` rejects symlinked `.bloodgrep/` dirs, non-regular or zero-byte segment files, hard-/sym-linked `delta.bgi`, mismatched repo roots, and unresolvable paths (`Fault.NoPath`). Legacy `index.db` triggers rebuild.

### 3. Global per-user multi-repo daemon (`bloodgrep.daemon`)

Add a single global daemon per user sharing one bounded RAM cache across attached repos:

- **Discovery & auth:** Runtime directory resolved from `BLOODGREP_RUNTIME_DIR` or the OS user cache/runtime directory (`0700` on Unix). `daemon.info` (`0600` on Unix) stores version, PID, loopback TCP port (`127.0.0.1:0`), 256-bit random token, and cache cap. Every RPC validates the token in constant time (`STATUS_REFUSED` on mismatch) over a single-buffer length-prefixed binary frame with `TCP_NODELAY`.
- **Single-owner repo actor:** One task owns `Vec<RepoState>` (each holding a `ReadMap`, `IndexStamp`, `LiveOverlay`, `path_to_id`, and dedicated `watch.Watch` with `coalesce_ms: 0u64, gitignore: true`), receiving `RepoCmd` messages over a channel with one-shot `Sink` replies.
- **Synchronous watcher drain:** Every `OP_SEARCH` drains queued `pkg/watch` events synchronously without waiting (immediate on Linux `inotify`; on macOS `FSEvents`, the OS can deliver events shortly after a write; reconciling on overflow or `.gitignore` changes) and skips unchanged entries to avoid spurious cache invalidations. Dirty overlays auto-persist atomically to `delta.bgi` after 2 s or 100 edits, and on detach/shutdown (compacting when thresholds are hit).
- **Shared 16-shard slab LRU cache (`GlobalCache`):** Bounded to `256 MiB` by default (`--cache-mb` / `BLOODGREP_CACHE_MB`), storing non-linear `Vec<u8>` bytes in intrusive doubly-linked shard slabs. `search_cached` searches cached bytes in place under a 1/16th shard mutex with zero `memcpy` and O(1) tail eviction. No-literal queries enumerate all live non-binary indexed files and **Scan** directly from RAM without walking.
- **Idle eviction & lifecycle:** Repos detach after `BLOODGREP_REPO_IDLE_S` (default 1,800 s); the daemon self-exits after `BLOODGREP_DAEMON_IDLE_S` (default 900 s) with zero attached repos. `bloodgrep index` reloads/attaches the repo; `bloodgrep drop` detaches (`flush=0`) before removing `.bloodgrep/`; `bloodgrep daemon start [--cache-mb N] | stop | status` manages the process explicitly. Detached spawns use `stdin/stdout/stderr: .Null` so killing a client or MCP server never blocks on inherited pipes.
- **Fast single-RTT client path:** `try_search` and `try_nominate` connect directly from cached `daemon.info` without an extra `OP_PING`, invoking lock-guarded `ensure_running` only when `daemon.info` is missing, stale, or mismatched.

### 4. Hybrid MCP timeout protection

`bloodgrep mcp` keeps its killable `mcp-worker` subprocess:

- When `!query.uses_pike(q)` (linear flat DFA), `mcp-worker` delegates full search to the daemon for low-latency RAM execution.
- When `query.uses_pike(q)` (potentially expensive PikeVM patterns), the daemon only nominates paths (`nominate_only=1`) and `mcp-worker` verifies the regex locally so `--timeout` aborts cleanly.

### 5. Updated module DAG

Extending ADR-0001 while keeping dependencies strictly acyclic:

- `main` -> `cli`, `mcp`, `daemon`
- `cli` -> `budget`, `search`, `query`, `index`, `files`, `uninstall`, `daemon`
- `mcp` -> `budget`, `search`, `query`, `index`, `daemon`
- `daemon` -> `search`, `query`, `index`, `files`
- `budget` -> `search`
- `search` -> `query`, `index`, `files`
- `index` -> `files`

## Consequences

- `package.blood` declares `ffi: Ffi { symbols: ["mallopt", "setsockopt"] }`: `setsockopt` for socket timeouts, and so that Blood's built-in `std.os.Libc` service can be provided for `std.os.stream_options` (`TCP_NODELAY`) and `watch.Watch.next_batch`; `mallopt`, on Linux only and only in `spoor index`, so that glibc opens the heap of each worker at once. There is no custom C or Rust code.
- Cold **Index** builds, on-disk **Index** size, `--no-daemon` disk queries, and daemon RAM queries all improve dramatically over SQLite while keeping exact result parity with `--scan`.
- Users can opt out of the daemon per invocation (`--no-daemon`) or force disk freshness checks (`--fresh`).
- See [BENCHMARKS.md](../../BENCHMARKS.md) for measured numbers on the 51k synthetic and Django corpora.
