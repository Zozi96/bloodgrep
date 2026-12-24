# 0005: Agent output contract v1, budget-spending ranking, and v0.2 agent features

- **Status:** Proposed
- **Date:** 2026-12-24
- **Release:** v0.2.0
- **Extends:** [0002-binary-index-and-global-daemon.md](0002-binary-index-and-global-daemon.md), [0003-agent-integrations.md](0003-agent-integrations.md)

## Context

spoor's output is correct, but it is not shaped for an agent that pays for every token:

- `spoor.search.Found.files` is in **walk order** (path-sorted). `max_per_file` keeps the *first* N matching lines of each file, and `spoor.budget.trim_step` cedes "the last shown match of the last file, otherwise the last file". So the **Budget** is spent on whatever comes first alphabetically. A definition in `src/z/…` loses to fifty call sites in `src/a/…`.
- The JSON document (`files[].{path,total_matches,matches[].{line,text,clipped}}`, `total_*`, `shown_*`, `omitted_*`, `truncated`, `roots`, `filters`) has no version marker. A hit cannot be referred to, and nothing lets a caller continue past the cut except re-running with a bigger `--max-tokens`.
- Broad queries spend the whole **Budget** on the first few files. Queries with no results return `0 matches (N examined)` and give no clue why.
- Agents issue many small queries per task. Each one costs a separate RTT and a separate **Budget**, and nothing says how fresh the answer is.

The **Index** already stores more than search uses today. `PostingRef.doc_freq` sits in every trigram directory record, `FileEntry.{mtime_ns,size,binary}` in every 32-byte file record, and `BaseHeader.{updated_ms,binary_count,file_count}` / `DeltaHeader.updated_ms` in the headers. The daemon drains `pkg/watch` events on every `OP_SEARCH`.

## Decision

Principle carried over from the GLOSSARY: ranking, dedup, rollups and diagnostics decide only **what is shown and in which order**. They never decide whether a line matches, and they never change `total_matches`, `total_files` or `examined_files`. Exact match parity with `--scan` holds as a *set*.

### 1. Versioned JSON output contract v1

- **Schema marker:** every JSON document gains a top-level `"schema": "spoor.search/v1"` as its first key. All existing field names keep their meaning and type: `files`, `path`, `total_matches`, `matches`, `line`, `text`, `clipped`, `total_files`, `examined_files`, `shown_matches`, `shown_files`, `omitted_matches`, `omitted_files`, `truncated`, `roots`, `filters`. v1 is **additive**: a consumer that ignores unknown keys keeps working. Within v1, fields are never renamed, removed or retyped; new keys are only ever optional. A breaking change becomes `spoor.search/v2`, and `--schema v1` (MCP `schema: "v1"`) stays available for at least one minor release after it.
- **New v1 fields:** `id` on every match. `lines` / `line_end` on merged windows (§2). `rank` (only with `--explain`). `folded` (§2). `next` (cursor or `null`). `mode` (`"hits"` | `"overview"`). `facets` (§3). `diagnostics` (§4). `freshness` and `telemetry` (§5). `queries` (batch, §5).
- **Hit handles:** `id = "<path>#L<line>.<ord>"`. `<path>` is exactly the emitted `path` value. `<line>` is 1-based. `<ord>` is the 0-based ordinal of the match span within that line, so two matches on one line are `#L42.0` and `#L42.1`. To parse, split on the *last* `#L`; line and ordinal are decimal, so paths containing `#L` stay unambiguous. A handle names a location, not content. It stays stable while the lines above it are unedited and the root is spelled the same way. MCP already requires an absolute `path`, so MCP handles are absolute and portable across calls.
- **Continuation cursor:** `next` is an opaque base64url string. Clients must not parse it. Its content:

  | Field | Size | Meaning |
  |---|---|---|
  | `ver` | u8 | cursor format, `1` |
  | `qfp` | u64 | FNV-1a fingerprint of the normalized **Query**, filters, root, ranking mode (`ranked`/`walk`), `max_per_file`, `max_line_chars`, drill-down filters |
  | `offset` | varint | number of ranked pieces already served (§2) |
  | `budget` | varint | `max_tokens` of the page that produced it |
  | `stamp` | u64 | `base.header_hash ^ delta.updated_ms` when an **Index** was used, else 0 |

  Cursors are **stateless**: no server-side session exists. Continuing re-runs the search, re-ranks deterministically, and skips `offset` pieces, so it works without the daemon. If `qfp` mismatches, the request fails with `cursor_mismatch`; the fingerprint is not a security boundary. If `stamp` differs, the corpus changed: the continuation still runs and reports `"cursor_drift": true`, because pieces may repeat or be skipped. CLI `--cursor TOKEN` and MCP `cursor` accept it; `--max-tokens` may override `budget`.
- **Expand by handle:** CLI `spoor expand <root> <handle>… [--before N] [--after N] [--max-tokens N]` and the new MCP tool `expand_hit` (read-only annotation, ADR-0003) return the current lines around each handle (default 10 before / 10 after). Output is budgeted and rendered with the same text/JSON rules. `path:LINE` and `path#LLINE` are accepted as shorthands for ordinal 0, so text-mode users can expand what they see. Expand always reads current content (the **Index** never decides content). If the file's mtime is newer than the cursor/response `freshness.served_ms`, it adds `"changed_since_hit": true`. A line beyond EOF yields an `out_of_range` entry, never an error for the whole batch.
- **Text output stays backward compatible:** the grammar is unchanged. That covers the `path (N matches[, +K omitted])` header, `  L<n>: text` lines, the `scope:` line, the `... (+N omitted …)` notice, the `finish_text` guarantees, and `-l` plain paths. Only the *order* of files and lines changes (§2). CLI text prints no handles or cursors. MCP text responses (read by models, not parsers) add one `next: <cursor>` line just before the notice, and `finish_text` reserves it alongside the notice.

### 2. Ranking that spends the Budget

**No index format change is required.** Every signal comes from fields already in `base.bgi`/`delta.bgi`, from the path, or from the matched line itself. `FORMAT_VERSION` stays `1`.

- **Rarity (document frequency):** for each **Required Text**, estimated df = min `doc_freq` over its trigrams, with base and delta summed. Tombstones make that an over-estimate, which is acceptable for a ranking signal. `idf = bitlen(N+1) - bitlen(df+1)` with `N = file_count`. This is integer log2, so ranking is reproducible across platforms and float-free. A piece scores the idf of the rarest Required Text its line actually contains, checked by substring test during verification. A single-literal query has constant rarity, so rarity matters for alternations, multi-term regexes, and batch allocation (§5). On the **Scan** / no-literal routes, df is unknown and the signal is neutral (0).
- **Structural tier** (dominant term), from the path and the line text, with no parser:
  - **3. Definition-like line:** the match sits in the name position after a declaration keyword (`fn`, `def`, `class`, `struct`, `enum`, `trait`, `interface`, `type`, `impl`, `func`, `function`, `const`, `let`, `var`, `val`, `module`, `namespace`, `#define`, optionally preceded by `pub`/`export`/`async`/`static`/visibility), or the line is `name:`/`name =` at indentation 0.
  - **2. Plain code.**
  - **1. Tests:** path segment `test`/`tests`/`__tests__`/`spec`, or basename `*_test.*`, `*.test.*`, `*_spec.*`, `test_*`, `*_tests.*`.
  - **0. Vendored/generated:** `vendor/`, `third_party/`, `dist/`, `build/`, `*.min.*`, `*.pb.*`, `*_generated.*`, `*.lock`, or the line was `clipped` and is longer than 4× `max_line_chars`. Most such paths are already **noise**. The tier matters under `--include-noise` and for what slips past `is_noise_path`.
- **Path depth/length:** shallower and shorter paths win small ties (`-depth`, then `-len/16`).
- **Recency:** `mtime_ns` from the nominating `FileEntry` (Index route), from `WalkRow` (`--fresh`), or from the daemon overlay. On the Scan route (where `mtime_ns == 0` today), only *matched* files are `stat`ed. Boost = `max(0, 4 - bitlen(age_days))` relative to the newest matched file. A boost from the session working set (§5) stacks on top.
- **Score:** `tier·64 + idf·4 + recency + path_terms`, integer. Ties break on `(path, line, ord)` ascending, so the order is total and deterministic, which cursors rely on. `--order walk` (MCP `order: "walk"`) restores today's order exactly; parity tests and humans who want it use that. `--explain` adds `rank: {score, tier, idf, recency, path}` per piece in JSON.
- **Candidate collection:** `search_bytes*` keep up to `max(max_per_file·4, 32)` candidate lines per file (still counting all of them) instead of the first `max_per_file`. Ranking then picks the best `max_per_file` per file. `max_per_file` becomes a display cap applied after ranking. `max_files` still caps distinct files before the token budget, now as the top-ranked files.
- **Dedup of identical lines:** pieces whose text is byte-identical after stripping leading/trailing whitespace (license headers, repeated imports) fold into the highest-ranked occurrence. That piece carries `folded: {count, ids: [first ≤3]}`; text adds `  (+N identical)` to the line. Folded lines are counted in `folded_matches`, never dropped in silence (GLOSSARY: **Budget**).
- **Window merge:** matches in one file whose lines are adjacent or overlapping become one **piece** (`line`…`line_end`, JSON `lines: [{line, text, id}]`). Windows overlap once `expand` context or a future `-C` is in play. The piece scores the max of its members plus 1 per extra member (cap +3). Each member keeps its own handle.
- **Packing order = ranked order. Trimming cedes the LOWEST-ranked piece first.** The ranked list is a flat list of pieces across all files (files themselves in `--files-only`/`-l`). The page shows the longest *prefix* that fits. Rendering groups the shown pieces by file: files in order of their best shown piece, pieces within a file in line order. Because the shown set is always a prefix, `offset` alone resumes it.

> [!WARNING]
> This replaces `budget.blood`'s current trim order. Today `trim_step` pops the **last file in walk order**, trimming it to one match before dropping it. Relevance plays no part. Under v0.2 `trim_step` removes the globally lowest-ranked shown piece, wherever its file sits. It has no "keep one match per file" protection: a file disappears when its last piece is ceded. The rest of the core formula is unchanged: `budget_bytes = max_tokens·4`, measure over rendered output, re-render and recompute counters after every step, `finish_text` for text, smallest valid document for JSON. `--order walk` reproduces the old trim order byte-for-byte.

Module DAG (extends ADR-0002 §5, still acyclic): new `spoor.rank` (score, dedup, merge) depends on `search` and `index` (df lookup). New `spoor.contract` (handles, cursor codec, fingerprint) depends on `query`. `budget` depends on `rank`, `contract` and `search`.

### 3. Faceted rollups (overview mode)

- **Trigger:** `mode: "overview"` is used when `total_files > 40` *and* the hits page would show fewer than half the matched files. It can be forced with `--overview` / MCP `overview: "on"` and disabled with `"off"`. Default: MCP `auto`, JSON `auto`, CLI text `off`. Text keeps its compatibility (§1) unless the user asks.
- **Content:** `facets.by_dir` uses the shallowest directory depth that yields 2–12 groups; the rest goes into `other`. Each entry has `{dir, files, matches, sample, cursor}`, where `sample` is the cluster's single highest-ranked piece. `facets.by_ext` holds `{ext, files, matches}`. `facets.top_files` holds the top 10 files by best piece, as `{path, total_matches}`. The v1 `files` array is still filled with the top-ranked files that fit, so v0 readers see sensible hits.
- **Drill-down:** each cluster's `cursor` is a cursor at offset 0 whose `qfp` includes the cluster filter. The equivalent explicit requests are re-running with `path = <dir>` (parent-index discovery via `find_index_root` already reuses the repo **Index**) and a new post-**Nomination** filter `--ext EXT` (MCP `ext`). Rollups are computed over the full matched set, which search already holds, so they cost no extra I/O.
- **Text form** (`--overview`): `overview: M matches in F files`, then one line per dir cluster (`  dir/  F files  M matches  e.g. path:L<n>: text`), one `  by ext:` line, the `scope:` line and the notice. The notice survives under `finish_text` as today.

### 4. Zero-result diagnostics and near-miss (design only; implemented next wave)

- **Diagnostics** (`diagnostics` in JSON, two lines after `0 matches` in text), from counters spoor has or can count cheaply:
  - Already available: `route` and its `why`, `examined`, `ruled_out` (`Nomination.ruled_out`), binary skips (`BaseHeader.binary_count` on the Index route, and nominated-but-not-examined from `search_bytes` returning `examined=false`), unreadable files (`read_into` failures, same signal), out-of-scope files (index files outside `rel_prefix`: `file_count` − scoped live count), and index age.
  - Must be added as walk counters (no index change): `noise` (counted at the `is_noise_bytes` check in `walk_paths*`), plus `ignored` and `hidden`. Those two are filtered inside `pkg/walk`. If `pkg/walk` cannot expose counts, they are reported as `null` ("unknown"), never estimated. The existing MCP hint ("re-run with hidden/no_ignore/include_noise") is attached whenever any skip count is non-zero or unknown.
- **Near-miss suggestions,** only for queries with a literal Required Text, never auto-substituted (the result stays `0 matches`):
  1. *Case variants:* if the query was case-sensitive, the ignore-case count.
  2. *Identifier reshapes:* snake ↔ camel ↔ Pascal ↔ kebab splits and joins (`getUserName` / `get_user_name` / `GetUserName` / `get-user-name`), at most 8 variants.
  3. *Trigram similarity:* the **Index** has no term dictionary, and v0.2 does not add one. Instead, query trigrams with `doc_freq == 0` locate the misspelled region. A T-occurrence pass over existing postings then nominates files containing ≥ 60% of the query's trigrams (cap 64 files). spoor reads those, extracts identifier tokens, and keeps a token only if trigram Jaccard ≥ 0.6 **and** Damerau-Levenshtein ≤ `max(1, len/5)`.
  
  Every suggestion is **verified** by a real search and shown with its hit count. There are at most 3 suggestions, under a 50 ms extra-time cap, and none at all on the Scan route. If this proves too slow, a term dictionary would be a separate `terms.bgi` segment under its own ADR, not a change to `base.bgi`.

### 5. Batch queries, temporal working set, per-response telemetry

- **Batch:** MCP `queries: [{query, …per-query options}]` and CLI `spoor search --batch FILE|-` (NDJSON) take up to 8 queries per request. All of them go through one daemon RTT (new `OP_SEARCH_BATCH`; this is a protocol change, not an index change) or one disk mapping. They share **one** Budget. Each query first gets a floor (header + its best piece). The rest is filled by merging the per-query ranked lists, ordered by `(rank within query, query index)`, so one broad query cannot starve a narrow one, and trimming cedes from the tail of that merged order. A hit found by several queries is shown once and referenced by id from the others. The response has `queries: [{query, total_matches, …, next}]` with an independent cursor per query, and the batch-level `telemetry`/`freshness` appear once.
- **Temporal working set:**
  - `modified_since=<ms | RFC 3339 | duration like 2h>` filters by `mtime_ns` from file records. It works with or without the daemon (`--fresh` for disk truth).
  - The daemon keeps a new **in-memory watch journal** per `RepoState`: a ring of 4,096 `(rel, wall_ms, add|modify|delete)` entries appended where `drain` already applies events. It is lost on detach or daemon restart and is never persisted.
  - `changed_since=<ms>` reads the journal. `changed_this_session` resolves to the start time of the MCP server process, a proxy for the agent session until §6 exists, or to `SPOOR_SESSION_START_MS` for the CLI.
  - When the journal does not reach back far enough (it started later or wrapped), spoor falls back to `mtime` and reports `working_set: {source: "mtime", complete: false}`.
  - Files in the working set get a +8 ranking boost even when not used as a filter.
  - **Freshness stamp** on every response: `freshness: {served_ms, index_updated_ms, live: bool, journal_since_ms}`. `index_updated_ms` is the max of base/delta `updated_ms`. `live` is true only when the daemon drained watch events for this request, so `--no-daemon` reports `false`.
- **Telemetry** in JSON (CLI text: only with `--stats`, on stderr): `telemetry: {tokens_served, budget_tokens, files_nominated, files_ruled_out, files_examined, latency_ms: {total, nominate, verify, rank_render}, index_age_ms, route}`. `tokens_served = ceil(bytes/4)` of the document *excluding* the telemetry object. A fixed 320-byte reservation is taken from the budget up front, so the self-referencing digits never break the fit. Telemetry is per response, local only, and never sent anywhere or persisted. Benchmark harnesses consume it from the JSON.

### 6. Session identity for future C2 session memory (design note; NOT implemented in v0.2)

- **Minting:** prefer the agent's own session id, namespaced as `agent:<name>:<id>`. Sources are the hook stdin `session_id` for Claude/Antigravity/Codex and `sessionID` in the OpenCode template. Otherwise `spoor hook session-start` mints `ses_` + 128 random bits (base32).
- **Carrying:** hooks read it from stdin. The MCP server takes it from the `initialize` params or the `SPOOR_SESSION` env, else one per server process. The CLI uses `--session` / `SPOOR_SESSION`. RPCs to the daemon carry it in the request frame. The daemon keys session memory by `(session, repo_root)` with the repo idle TTL. Session data stays in daemon RAM only (runtime dir `0700`).
- **v0.2 scope:** nothing is minted, carried or stored. The JSON key `session` is reserved and not emitted. Cursors and handles stay session-independent by design, so C2 can be added without a contract bump.

## Consequences / risks

- **Ranking precision risk:** the tier rules are language-agnostic heuristics. A misfire puts a call site above the definition, or demotes a real `test_utils` helper, and then the Budget is spent *worse* than walk order on that query. Mitigations: the integer, deterministic, explainable score (`--explain`); one escape hatch (`--order walk`); totals and counters never affected; tier rules kept in one table in `spoor.rank` with per-language tests.
- **Quality gate, recall@budget:** a pinned benchmark of `(repo, query, gold locations)` on the Django and 51k corpora from `BENCHMARKS.md`, with gold being definition sites plus hand-labelled key uses. It measures the fraction of gold locations present in the rendered output at 500 / 1,000 / 2,000 tokens. Ranked order ships only if aggregate recall@budget beats walk order at every budget and no query class (definition lookup, usage survey, string/config search, test lookup) regresses by more than 2 points. CI runs it alongside parity tests, which compare match *sets* and the `--order walk` bytes.
- **Cost:** ranking needs all candidates before packing (up to 4× more lines kept per file), plus a `stat` of matched files on the Scan route. Target: p50 latency regression ≤ 5% on the ADR-0002 benchmark queries.
- **Cursor drift:** under live edits a continuation may repeat or skip pieces. This is flagged, not prevented, which is the price of stateless cursors.
- **Contract surface:** v1 freezes field names. Every new key is a permanent commitment, and the MCP tool schemas and the six integration templates (ADR-0003) must be updated for `expand_hit`, `cursor`, `queries`, `overview` and `order`.
