# 0006: spoor v0.3 architecture, zero-token Code Graph, structured edits, and roadmap

- **Status:** Proposed (architecture and roadmap agreed; not yet implemented)
- **Date:** 2026-12-24
- **Extends:** [0001-modular-layout.md](0001-modular-layout.md), [0002-binary-index-and-global-daemon.md](0002-binary-index-and-global-daemon.md), [0003-agent-integrations.md](0003-agent-integrations.md), [0005-agent-output-contract-and-ranking.md](0005-agent-output-contract-and-ranking.md)

> **Reopened / superseded prior decisions**
>
> - _Reopens [ADR-0002](0002-binary-index-and-global-daemon.md) (§2):_ moves the default **Index** location from `<repo>/.spoor/` to the platform user cache (`~/.cache/spoor/<repo-hash>/`), with `--local` opt-in and auto-detection of existing `<repo>/.spoor/`, and upgrades the binary segment format from `BGIDX001` to `BGIDX002` (adding `--hidden` coverage metadata and daemon-served `mtime_ns`).
> - _Reopens [ADR-0005](0005-agent-output-contract-and-ranking.md) §1:_ introduces compact JSON `v2` as the MCP default to eliminate the ~20% redundant `<path>#L<line>` `id` overhead and small-needle metadata overhead, while preserving `spoor.search/v1` under `--schema v1`.
> - _Reopens [ADR-0005](0005-agent-output-contract-and-ranking.md) §9:_ extends the daemon **Journal** to record deleted paths alongside added and modified paths.
> - _Reopens [ADR-0005](0005-agent-output-contract-and-ranking.md) §11:_ extends **Session** memory (`Memory`) across all read surfaces (`search_code`, `read_code`, `graph`) and adds `deleted_since_sent` notifications.
> - _Reopens [ADR-0005](0005-agent-output-contract-and-ranking.md) §15 (C7):_ introduces a persistent, zero-LLM-token **Code Graph** sidecar (`BGGPH001`: `graph.bgi` + `graph_delta.bgi`) built in a single pass with `base.bgi` for `<5 ms` multi-hop graph queries.
> - _Reopens [ADR-0003](0003-agent-integrations.md) & [ADR-0005](0005-agent-output-contract-and-ranking.md) §16:_ lowers the unindexed hook activation threshold from 2,000 to 500 files (while staying active in any indexed repo regardless of size), adds `Glob`/`find`/`fd` → `find_files` redirection, stops passing through `Grep` calls with `-g`/`-t`/`-A/-B/-C`/`-U`, and adds advisory **Dangling Reference** warnings on deletion and signature edits (still never auto-indexing silently and never blocking edits).

## Context & Positioning

An audit of `spoor v0.2.0` (`3cacc6e`) against `bgrep` (Blood), `ripgrep`, `microsoft/tgrep`, `CodeGraph`, `Graphify`, `codebase-memory-mcp`, and `Serena` identified both structural strengths and concrete gaps:

| Tool category | Rival approach | `spoor v0.3` positioning |
|---|---|---|
| `bgrep` (Blood), `ripgrep` | Stateless text scanners bound to `rg` output parity. | Competes in `--scan` speed and closes flag gaps (`-g`, `-t`, `-A/-B/-C`, `-U`, `--hidden`, `find_files`), while adding what a stateless scanner cannot offer: **Session** memory, ranked **Budget** output, live modified/deleted tracking, **Code Graph**, and **Structured Edits**. |
| `microsoft/tgrep` | Trigram **Index** + TCP server with `rg` flags, but 22× larger on 51k files and 1–4 h reconciliation lag if watcher events drop. | Already 1.5×–15.3× faster and 6.4× faster to build; adding `-g`/`-t`/`-A/-B/-C`/`-U` and indexed `--hidden` coverage in `BGIDX002` covers every axis. |
| `CodeGraph`, `Graphify`, `codebase-memory-mcp` | Heavy AST/LLM indexing (77–1,880 s, 185–420+ MB); `Graphify` spends LLM tokens and incremental updates can drop edges. | Persistent `graph.bgi` built 100% algorithmically in pure Blood (**0 LLM tokens, 0 embeddings, 0 external deps**): ≤2 s cold build on Django, ≤25 MB total **Index**, `<5 ms` queries, 0 ms live watcher updates, plus exact regex/text/config search. |
| `Serena` (LSP) | Symbolic navigation and editing backed by per-language LSP processes (heavy RAM, slow startup). | Single binary (~1–2 ms startup, minimal RAM), 15 Tier-1 languages plus Tier 2 with zero LSP configuration, providing **Surgical Read** and atomic **Structured Edits**. |

Specific gaps found in `spoor v0.2.0` code that drive this design:

1. **File discovery & flags:** no `find_files`/glob search despite `path_to_id` already living in daemon RAM; `parse_builtin_grep` in `src/hook/hook.blood` passes through whenever an agent uses `glob`, `type`, `include`, `-A/-B/-C`, or `multiline`.
2. **Scan performance:** `walk_paths_parallel` in `src/files/files.blood` walks on a single thread and sorts all paths before searching; `spoor --scan` trails `rg` by ~2× on Django (188–206 ms vs 87–125 ms).
3. **Redundant `stat()` & RAM cache bypass:** `with_mtime` in `src/search/search.blood` executes an extra `stat()` per matched file during ranked searches (`synth51k` rises from 157 ms to ~415–450 ms); query-time symbol/reference/explore reads bypass the daemon's `256 MiB` `GlobalCache` (`619 ms` on `synth51k`).
4. **Deletions omitted from live state:** `Journal` in `src/daemon/journal.blood` ignores deleted files, and `Memory` in `src/daemon/memory.blood` neither emits `deleted_since_sent` nor covers non-search read paths. `spoor status` reports counts only and walks single-threadedly.
5. **Token overhead:** `id` strings (`<path>#L<line>`) consume ~20% of a 2,000-token `spoor.search/v1` JSON page, and fixed metadata causes small-needle `search --json` calls to spend more tokens than raw `rg`. No **Surgical Read** exists to fetch just a symbol body or ±N lines after a match.
6. **Graph depth & edits:** v0.2.0 provides 1-hop name-matched symbol analysis only (no multi-hop impact, `call_path`, import dependency/cycle graph, `dead_code`, or **Architecture Map**), and no **Structured Edits**.

## Hard Invariants & Guardrails

1. **100% pure Blood, single binary, zero external C/Rust/AST dependencies:** no `tree-sitter`, no Neo4j, no SQLite, no subprocess LSP requirement.
2. **Zero LLM tokens and zero embeddings:** **Index** building, incremental watcher updates, and every **Code Graph** computation (`impact`, `call_path`, `file_deps`, `dead_code`, **Architecture Map** hubs and communities, semantic symbol diffs) are 100% deterministic pure-Blood algorithms running completely offline.
3. **Size and latency ceilings:**
   - Total on-disk **Index** (`base.bgi + graph.bgi`): **≤ 25 MB** on Django (vs 185.9 MB for CodeGraph).
   - Single-pass cold build (`base.bgi + graph.bgi`): **≤ 2 s** on Django and **≤ 5 s** on `synth51k`.
   - Warm daemon **Code Graph** queries: **< 5 ms**.
   - Indexed `search -l`: holds the existing **4–14 ms** range without regression; `--scan` closes the gap against `rg`/`bgrep`.
4. **Honesty and freshness:** every **Code Graph** edge declares its **Edge Confidence** (`import_resolved`, `scope_resolved`, `name_match`). Watcher updates remain synchronous (0 ms lag). Output omitted by a **Budget** is always counted, and **In Context** is never claimed without proof.
5. **Zero git pollution by default:** **Index** files live in the user cache (`~/.cache/spoor/<repo-hash>/`, or OS equivalent) unless `--local` is requested or an existing `<repo>/.spoor/` directory is detected.
6. **Zero MCP schema bloat:** all v0.3 capabilities consolidate into **7 polymorphic MCP tools** (same tool count as v0.2.0) while keeping granular CLI subcommands.

## Decision

### §1. Storage, `BGIDX002`, and compact JSON `v2`

- **Default user-cache location:** `spoor` stores **Index** segments under `~/.cache/spoor/<repo-hash>/` (platform-appropriate user cache directory) so repositories never accumulate untracked `.spoor/` artifacts or `.gitignore` changes. `--local` selects `<repo>/.spoor/`, and repositories that already contain `<repo>/.spoor/` continue to be detected automatically.
- **`BGIDX002` format:** upgrades `base.bgi` and `delta.bgi` with a `--hidden` coverage bit (allowing indexed `--hidden` searches without degrading to **Scan**) and daemon-served `mtime_ns`. Reading an older `BGIDX001` **Index** triggers a clean rebuild with an explicit notice.
- **Compact JSON `v2`:** MCP defaults to a compact `v2` schema that groups lines per file instead of repeating `<path>#L<line>` on every match (reclaiming the ~20% `id` overhead) and trims small-needle metadata so even tiny **Queries** spend fewer tokens than raw `rg`. `spoor.search/v1` remains available via `--schema v1` (and MCP `schema: "v1"`).

### §2. `#1` scan engine and `bgrep`/`tgrep` flag parity

- **True parallel walk + search pipeline:** replace the single-threaded, pre-sorted walk in `walk_paths_parallel` with a parallel walk feeding search workers directly, and parallelize `spoor status`.
- **SIMD multi-literal prefilter:** add AVX2/Teddy multi-literal SIMD prefiltering (`std.simd.u8x32`) in `src/query/` and `src/search/` alongside existing single-literal fast paths.
- **Eliminate redundant I/O:** serve `mtime_ns` directly from the daemon/**Index** during ranked searches instead of issuing an extra `stat()` per matched file, and route symbol/read operations through the daemon's shared `256 MiB` `GlobalCache` RAM slab instead of re-reading from disk.
- **Zero-walk `find_files` (`spoor files`):** answer filename, path, glob, and **Near Miss** path searches straight from `path_to_id` in daemon RAM, ranked by recency, depth, and size.
- **Flag parity and query algebra:** support `-g`/`--glob`, `-t`/`--type`, **Budget**-bounded context lines (`-A`/`-B`/`-C`), `-U` multiline matching, indexed `--hidden` coverage, and file/window boolean and proximity **Queries** (`A AND B NOT C`, `A NEAR/N B`).

### §3. Live workspace awareness (modified and deleted)

- **Upgraded Journal (`src/daemon/journal.blood`):** record **added, modified, and deleted** paths (fixing the v0.2.0 omission of deletions) plus compact symbol signature snapshots for semantic diffs.
- **Unified deletion alerts in Session memory (`src/daemon/memory.blood`):** flag previously sent files that have been removed with `deleted_since_sent` alongside `changed_since_sent`.
- **`workspace_changes` (`spoor changes`):** expose three modes:
  - `files`: added, modified, and deleted files since a **Session** start, timestamp, or **Cursor**.
  - `symbols`: added, signature-changed, and deleted **Definitions** versus **Session** start or `git` diff (completed with `graph.bgi` in Wave 3).
  - `dangling`: **Dangling References** (imports or calls pointing to deleted files or removed/renamed **Definitions**).

### §4. Persistent zero-token Code Graph (`BGGPH001`)

- **Single-pass pure-Blood extraction:** promote **Java** to Tier 1 in `src/symbols/` alongside the 14 existing Tier-1 languages (**C, C++, C#, PowerShell, and Shell** were already Tier 1 on `4fc1a60`, yielding **15 Tier-1 languages** total plus Tier 2 generic coverage). During `spoor index`, extract trigram postings and **Code Graph** facts in the **same single file-read pass**.
- **Binary format (`graph.bgi` + `graph_delta.bgi`):** `mmap`-backed sidecar bound to `base.header_hash`, kept live at 0 ms lag by `RepoState.drain_watcher`. Stores **Definition** records (spans, signature hash, visibility/export, language), resolved per-file import edges, inheritance/impl edges, and call edges.
- **Explicit Edge Confidence:** every edge is tagged `import_resolved`, `scope_resolved`, or `name_match`. Consumers never confuse name-based matches with import-resolved relationships.
- **Deterministic `<5 ms` primitives (0 LLM tokens):**
  - `explore`: single-call budgeted overview backed by `graph.bgi`.
  - `impact`: bounded multi-hop (N-hop) blast radius and `impact --changed` driven by **Journal** / `git diff`.
  - `call_path`: shortest path between two **Definitions** via BFS over `graph.bgi`.
  - `file_deps`: module `importers`, `dependencies`, and dependency `cycles` via Tarjan SCC.
  - `dead_code`: unreferenced **Definitions**/exports, always declaring dynamic-dispatch and entrypoint limits.
  - `arch_map` (**Architecture Map**): hubs/"god nodes" ranked by degree/PageRank plus deterministic module community clustering.

### §5. Surgical Read and unified token savings

- **`read_code` (`spoor read`):** fetch only a **Definition** body (`symbol`), a ±N line range around `<path>#L<line>`, or a file outline within a **Budget**, preventing full-file reads after every search match.
- **Unified Session memory:** extend `Memory` tracking to `search_code`, `read_code`, and `graph` (`seen=refs|delta|full`), so unchanged **Pieces** returned by any read tool collapse to references and report `changed_since_sent` or `deleted_since_sent` when mutated.

### §6. Safe Structured Edits (`edit_code`)

- **Operations:**
  - `rename_symbol` (`spoor rename`): multi-file rename aware of code vs imports vs strings vs comments using `graph.bgi` and **Edge Confidence**.
  - `batch_replace` (`spoor replace`): scoped multi-file replacement constrained by `-g`/`-t`/path scope.
  - `edit_symbol` / `insert_after_symbol` (`spoor edit`): single-file **Surgical Read**-matched symbol edits (Serena-style) that avoid rewriting whole files.
- **Tiered safety contract:**
  - Multi-file operations (`rename_symbol`, `batch_replace`) default to `dry_run=true`, returning an **Edit Plan** unified diff for inspection. Applying requires explicit confirmation plus optimistic `Ident` (hash + `mtime`/size) checks and atomic multi-file rollback if any target fails validation or writing.
  - Single-file operations (`edit_symbol`, `insert_after_symbol`) may apply directly (`dry_run=false` allowed) only when the caller supplies the `expected_hash` obtained when reading the **Definition**.
- **Synchronous post-edit integrity:** every applied **Structured Edit** updates `delta.bgi`, `graph_delta.bgi`, `GlobalCache`, and `Memory` synchronously and returns an immediate **Dangling Reference** check.

### §7. Consolidated 7-tool MCP surface, granular CLI, and upgraded 6-agent hooks

**MCP tools (7 polymorphic tools, 0 schema inflation):**

| Tool | Modes / Purpose |
|---|---|
| `search_code` | Indexed trigram + regex/SIMD search, `-g`/`-t`, budgeted `-A/-B/-C`, `-U`, `--hidden`, boolean/proximity algebra, `also` batch, ranking, **Rollups**, **Cursors**, **Session** memory, compact JSON `v2` (`schema: "v1"` opt-in). |
| `find_files` | Zero-walk filename/path/glob/**Near Miss** search from daemon RAM, ranked by recency/depth/size. |
| `read_code` | **Surgical Read**: symbol body, `<path>#L<line>` ±N window, or file outline, tracked in **Session** memory. |
| `graph` | `explore`, `def`, `refs`/`callers`/`callees`, `impact` (N-hop + `changed`), `call_path`, `file_deps` (`importers`/`dependencies`/`cycles`), `dead_code`, `arch_map`. |
| `workspace_changes` | `files` (added/modified/deleted), `symbols` (added/signature-changed/deleted), `dangling` (**Dangling References**). |
| `edit_code` | `rename_symbol`, `batch_replace`, `edit_symbol`, `insert_after_symbol` with tiered safety, rollback, sync refresh, and post-edit **Dangling Reference** check. |
| `index_manage` | `action: status | build | drop` (consolidates v0.2's `index_status`, `index_repo`, and `drop_index`). |

**Granular CLI subcommands:** `search`, `files`, `read`, `def`, `refs`, `explore`, `impact`, `path`, `deps`, `dead`, `arch`, `changes`, `rename`, `replace`, `edit`, `index`, `status`, `drop`, plus `daemon`, `setup`, `doctor`, `hook`, `uninstall`, and `mcp`.

**Upgraded 6-agent hooks (Claude Code, Antigravity, Codex, OpenCode, Grok Build, Hermes):**
- Never auto-index silently on `SessionStart`.
- Activate in any indexed repo (any size) or unindexed repos with **≥ 500** examinable files (down from 2,000).
- Redirect `Glob`/`find`/`fd` → `find_files` and stop passing through `Grep`/`rg` calls using `-g`/`-t`/`-A/-B/-C`/`-U`.
- Advisory (never blocking) guardrails: pre-edit fan-out warning plus **Dangling Reference** warnings when deleting files or removing/renaming **Definitions**.

### §8. Explicitly out of scope for v0.3

- Multi-repo / cross-repo federation (C8 → deferred to `v0.4`).
- Any LLM call, external API, embedding model, or vector database during indexing or **Code Graph** construction.
- C/Rust/`tree-sitter` FFI bindings or external storage engines (Neo4j, SQLite).
- Replacing the agent's general arbitrary-text `Edit`/`apply_patch` tool for unstructured single-file edits.
- Silent auto-indexing in `SessionStart`.
- Compressed-archive search (`-z`) and full PCRE2 lookarounds/backreferences.

### §9. Four-wave roadmap

1. **Wave 1 — `#1` Scan Engine, Files, Flags & Token Optimization:** parallel walk+search pipeline, parallel `status`, AVX2/Teddy multi-literal SIMD prefilter, zero-extra-`stat` daemon ranking, daemon `GlobalCache` reads for symbols/reads, user-cache storage (`--local` opt-in), `BGIDX002` with indexed `--hidden`, `find_files`, `-g`/`-t`/`-A/-B/-C`/`-U`, boolean/proximity algebra (`A AND B NOT C`, `A NEAR/N B`), **Surgical Read** (`read_code`), compact JSON `v2` (`--schema v1`), unified `Memory`.
2. **Wave 2 — Live Workspace Changes, Deletions & Hooks:** record deletions in **Journal**, emit `deleted_since_sent` in **Session** memory, `workspace_changes` (`files`, `dangling`), upgraded 6-agent hooks (500-file threshold, `Glob`/`find`/`fd`, full flag interception, advisory deletion/signature **Dangling Reference** alerts).
3. **Wave 3 — Persistent Zero-Token Code Graph (`BGGPH001`) & Tier-1 Expansion:** promote Java to Tier 1 alongside the 14 existing Tier-1 languages (C, C++, C#, PowerShell, and Shell were already Tier 1 on `4fc1a60`, yielding **15 Tier-1 languages** + Tier 2), single-pass `graph.bgi` + live `graph_delta.bgi` (0 LLM tokens, 0 external deps), explicit **Edge Confidence**, `<5 ms` primitives (`impact` + `impact --changed`, semantic `symbols` diff in `workspace_changes`, `call_path`, `file_deps`/Tarjan SCC `cycles`, `dead_code`, **Architecture Map** `arch_map`).
4. **Wave 4 — Safe Structured Edits (`edit_code`), 7-Tool MCP Consolidation & Benchmarks:** `edit_code` (`rename_symbol`, `batch_replace`, `edit_symbol`, `insert_after_symbol`) with tiered safety, atomic rollback, synchronous daemon/graph/memory refresh, and post-edit **Dangling Reference** check; consolidate MCP to 7 polymorphic tools with `--schema v1` compatibility; run the 4-axis benchmark suite and update `BENCHMARKS.md` and `README.md`.

### §10. Official four-axis deterministic benchmark suite (0 LLM cost)

1. **Search and scan speed:** `spoor` (`daemon`, `disk`, `--scan`) vs `bgrep`, `bgrep --cache`, `microsoft/tgrep` (`disk`, `serve`), and `ripgrep` across small (<1k), Django (7k), and `synth51k` (51k) corpora in `-l` and full output, plus `find_files` vs `fd`/`bfd`.
2. **Code Graph, indexing, and live consistency (0 LLM tokens):** `spoor v0.3` vs `CodeGraph`, `Graphify`, and `codebase-memory-mcp` on cold build time, total disk footprint, warm query latency (`explore`, `impact`, `call_path`, `dead_code`, `arch_map`), and **7-mutation incremental consistency** (PipesHub-style: 15-file rename, deleted file, moved file + importers, new feature, removed method, emptied file, move with re-export).
3. **Structured Edits and deletion safety:** `spoor edit_code` + `workspace_changes` vs `Serena` and native agent workflows (calls, latency, tokens read/written, **Dangling Reference** detection).
4. **15-task MCP-vs-MCP deterministic eval:** pass rate, call count, latency, and **total tokens including MCP tool schema overhead** across search, navigation, impact, deletion, and refactoring tasks.

## Consequences & Risks

- **Blood pre-alpha pin & stdlib gaps:** Blood `0.0.22` evolves quickly; adding Teddy/AVX2 prefiltering, glob matching, `-U` multiline scanning, and atomic multi-file rollback in pure Blood risks compiler/stdlib friction. Each wave must keep strict unit/E2E parity checks before proceeding.
- **`BGGPH001` size and build-time discipline:** storing resolved edges plus per-file symbol snapshots can bloat the **Index** on dense monorepos. Enforcing the ≤25 MB Django size ceiling and ≤2 s Django / ≤5 s `synth51k` single-pass build ceilings as hard wave gates protects v0.2's core advantage.
- **Atomic multi-file write edge cases:** writing temp files and renaming across multiple directories cannot be globally atomic under OS crashes or cross-device mounts; **Edit Plan** rollback handles per-file failures in-process by restoring original bytes from memory/temp backups and verifying `Ident` before each rename.
- **Schema and path migration ergonomics:** shifting default storage to `~/.cache/spoor/<repo-hash>/` and default MCP JSON to `v2` affects users with scripts tied to `<repo>/.spoor/` or `spoor.search/v1`; auto-detecting existing `<repo>/.spoor/`, supporting `--local`, and preserving `--schema v1` keep migration reversible.
