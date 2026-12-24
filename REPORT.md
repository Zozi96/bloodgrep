# bloodgrep v0.1 — internal report

> **Rename note (2026-12-24):** this tool is now called **spoor** (see
> docs/adr/0004-rename-to-spoor.md). This report is a historical record
> of v0.1 and keeps the name in use at the time.

> **Note (2026-12-23):** the benchmarks in this report have been
> superseded by [BENCHMARKS.md](BENCHMARKS.md), which measures
> bloodgrep against the popular search tools (ripgrep, grep, git
> grep, ag, ugrep, tgrep) on a 51k-file synthetic corpus and a real
> Django clone. This report is kept unchanged as the historical
> record of the v0.1 build.

Date: 2026-12-23 CST · VM Linux x86-64 · Blood 0.0.19 (#5e13f0cd), pinned.
Status: v0.1 built, tested and measured locally. Local git repo only —
no GitHub repo, no push, no publication (Zozi's call, as with FastScope).

## What shipped

| Command | State |
|---|---|
| `bloodgrep index [path] [--rebuild]` | ✅ full build + incremental update + compaction triggers |
| `bloodgrep search <pattern> [path]` | ✅ indexed / scan / threshold logic, `--json`, `--budget`, `-F -i -w`, `--scan`, `--index` |
| `bloodgrep status [path]` | ✅ manifest counts by state, size, age, read-only pending diff |
| `bloodgrep drop [path]` | ✅ removes db + WAL sidecars + `.bloodgrep/` dir |
| `bloodgrep mcp` | ✅ stdio MCP: initialize, ping, tools/list, tools/call (`search_code`); tested with a real client (tests/mcp_client.py) |

LOC: 2,753 lines of Blood total (index 1043, mcp 329, query 298,
search 267, budget 266, main 242, trigrams 190, files 118), including
inline tests.
Binary: 6,321,992 bytes. Startup (`--version`): 1.31 ms median of 15.

## Design decisions

- **Reuse, then harden.** The scan engine, trigram primitives and
  literal extraction are the spike code (itself a port of
  prometheus-kit's semantics), restructured: `search` returns its matches and
  how it picked the files as data, and `budget.present` turns them into
  a string, so neither the CLI nor the MCP server owns search logic.
- **One parser per pattern** (after v0.1). The spike's hand-written
  literal extraction disagreed with the engine on `[[:alpha:]]`,
  `\p{Lu}`, `\<`, `(?x)`, `\x{41}`, `\u0041` and Unicode `-i`, and an
  indexed search could miss files a scan found. query.blood replaces it:
  the engine's own parse tree now supplies both the matcher and the text
  every match must contain, `-F` goes through the same engine, and
  refusals are returned as data. Under `-i`, `s` and `k` also match
  U+017F and U+212A, so up to three of them per text are looked up in
  both spellings, except in patterns with a `[...]` class, which use
  only the text the engine names after folding and otherwise scan.
  Regexes use the engine's runtime grammar, as the kit does: `a++` and
  `a**` stack, and `(?x)` ignores spaces inside classes. Unlike the kit,
  which refuses it, `(?-u)x.$` is accepted and matches raw bytes, so it
  no longer finds `xé`. Regexes keep the default length and compile
  budget, which refuses many costly patterns but does not bound search
  time: `(?:\w??){4000}[~%]` still runs for over 12 s on 44 MB, as it
  did in v0.1 (see the next point). `-F` text may be up to 1 MiB once
  escaped.
- **MCP searches run in a process that can be killed.** The regex engine
  cannot be interrupted in the middle of a match, and one 2 MB line can
  keep it busy for over 25 s, so a deadline checked between lines would
  not hold. `bloodgrep mcp` passes each search to a worker process and
  kills it after 10 s (`--timeout` changes that); the caller gets a tool
  error and the next search starts a new worker. The limit covers
  compiling, walking, index reads and matching. It does not cover
  `bloodgrep search`, memory use, or the wait of other requests, which
  are still answered one at a time. The worker exits when the server
  does, even in the middle of a search. Cost on a generated 44 MB tree
  (Apple silicon): about 3 ms on a 125 ms search, and 3 ms once to start
  the worker.
- **Index inside the repo** (`<repo>/.bloodgrep/index.db`), auto-excluded
  from walks (`.bloodgrep` is a noise segment). `.gitignore` semantics
  follow ripgrep via pkg/walk: rules apply inside git repositories
  (RepoOnly policy). A directory with a `.gitignore` but no `.git`
  gets no ignore handling — same as rg and the kit; the integration
  fixtures carry a `.git` marker for this reason.
- **One Index module** (after v0.1). index.blood answers which files a
  search must read, or why it cannot say; paths, freshness, trigrams and
  SQLite are private to it. Files are known by their path under the
  root, so any spelling of the root works. Binary files get a row and
  are not read again until they change; files that cannot be read stay
  pending. Changed files are folded in at once under a new id (v0.1
  marked them dirty and re-read them on every search until compaction).
  Their old ids stay in the posting lists, where no row answers to them.
  Compaction (full rebuild) triggers when more than 15% of all ids are
  stale, or when more than 2,000 files are new or changed. A rebuild is
  one transaction and `index` runs take turns, so an interrupted or
  parallel run leaves a usable index. Searches read rows and postings
  from one snapshot. An index from another folder or another version, or
  a damaged one, is refused with the reason and replaced by the next
  `index`. One that is only locked is waited for, never deleted. A file
  counts as indexed only if its time and size are still those of the
  walk before and after it was read. A `.bloodgrep` that is a link is
  left alone: a repo could ship one that leads outside.
- **Freshness at search time is a walk + stat sweep** (no content
  reads except nominated, changed and new files). Modified, added and
  deleted files are reflected in the very next search with no manual
  reindex — proven by the CLI suite on a 2,100-file fixture.
- **Threshold.** Below 2,000 examinable files, search always scans
  and says so on stderr (MCP callers are only told when an index would
  have paid off); `--index` overrides, `--scan` forbids.
- **Budget: the core formula, implemented from its spec.** The trim
  loop (budget.rs semantics: bytes = tokens×4 saturating, measurement
  over the rendered output, head step ceding matches then files,
  counters recomputed per step, finish_text for text, no finish for
  JSON) is implemented in budget.blood from the written specification
  in bloodgrep-ref/budget/BUDGET.md, which was extracted from the
  core's Rust sources. Note: the verbatim Blood code of the PR #143
  port could not be extracted — the research agent hit a platform
  execution-risk alert when running git commands against the
  prometheus clone and stopped, per its instructions; it documented
  the formula completely instead, and this implementation follows
  that document. Empirical check: with budgets disabled the result
  sets are byte-identical to the kit's; under default budgets the
  cut points follow the same formula (notice text is bloodgrep's own,
  a declared divergence that shifts cut points vs the kit).
  The JSON trim omits the core's pathological-scope shrinking (the
  same residual PR #143 declared).
- **The bsqlite "insert anomaly" is solved — it never existed.**
  Root cause found by controlled benchmark (bloodgrep-ref/bsqlite/
  RESULT.md): the spike's `insert_files_ms` interval silently
  included sorting 34.86M (trigram, id) pairs (measured 25–28 s
  alone). Real row-by-row inserts run ~45k rows/s; the mitigations
  bloodgrep actually uses, measured: chunked multi-row INSERTs
  (500/chunk, literals escaped) at 202k rows/s in the real build
  (51,006 file rows in 252 ms), and `PRAGMA journal_mode=WAL` +
  `synchronous=NORMAL` (~4.5× on insert loops; the index is a
  rebuildable cache, so NORMAL is the right trade). bsqlite's
  prepared Statement API also exists and measured 68–79k rows/s —
  not needed given the multivalue numbers.
- **MCP by hand.** Messages are read and written with `std.json`, so
  only strict JSON is accepted (numbers keep raw token text so ids
  echo byte-exact; of a repeated key the last one counts, and half of
  a surrogate pair is read as U+FFFD). The server is deliberately minimal: no resources,
  prompts, progress or cancellation.

## Measurements (median of 7 unless noted; JSON, budgets off)

Corpus: the spike's generated 51,006-file repo (255 MB). The VM's
absolute speed drifted ~1.2–1.45× between passes today (also measured
by the bsqlit
...[truncated 3905 chars]