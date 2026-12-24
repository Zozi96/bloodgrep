# Benchmarks: bloodgrep vs the popular search tools

> **Rename note (2026-12-24):** this tool is now called **spoor** (see
> [docs/adr/0004-rename-to-spoor.md](docs/adr/0004-rename-to-spoor.md)).
> The measurements below were taken before the rename, under the old
> name `bloodgrep`; the name is kept in this file as the historical
> record of what was measured.

Measured 2026-12-24 on Linux x86-64 (remote VM), median of 7 runs with
1 warmup run first, warm cache, `-l` mode (plain file names only).
`bloodgrep` is compared against `ripgrep`, GNU `grep`, `git grep`, and
`tgrep` (`microsoft/tgrep`).

> **Version measured:** `bloodgrep` **0.1.2** built with **Blood 0.0.21**
> (`--release`), using the compact binary `mmap` index (`base.bgi` +
> `delta.bgi`), parallel SIMD search engine, and global per-user daemon
> (default `256 MiB` 16-shard LRU RAM cache). Prior SQLite / Blood 0.0.19
> numbers are kept below for historical comparison.

## Methodology

- Median of **7 runs** with 1 warmup run first, warm OS page cache,
  `-l` mode (file names only) for pure search speed.
- `bloodgrep` is measured in three modes:
  - **`bloodgrep-daemon`**: default indexed search via the global
    per-user daemon (synchronous `pkg/watch` drain + shared `256 MiB`
    LRU RAM cache).
  - **`bloodgrep-disk`**: `--no-daemon`, zero-walk `mmap` over
    `base.bgi` + `delta.bgi` (including `all_live_mmap` for literal-less
    queries).
  - **`bloodgrep-scan`**: `--scan`, parallel walk + SIMD search without
    an index.
- `tgrep` is measured in both modes: **disk** (on-disk index, no server)
  and **serve** (resident server after initial indexing completes).
- Extra run with **full output** (bloodgrep JSON via daemon vs `rg`
  text) on Q1 and Q2 of each corpus, median of 5.
- Three-way parity check: `bloodgrep --no-daemon`, `bloodgrep` (daemon),
  and `bloodgrep --scan` compared in unlimited `--json` mode across
  all queries on both corpora.

## Versions

| Tool | Version |
|---|---|
| bloodgrep | 0.1.2 (Blood 0.0.21, `--release`) |
| ripgrep (`rg`) | 14.1.0 |
| GNU grep | 3.11 |
| git grep | git 2.56.1 |
| tgrep (`microsoft/tgrep`) | 1.3.3 |
| ag / ugrep | not installed on this VM |

## Corpora

| Corpus | Files | Size | Description |
|---|---|---|---|
| synthetic-51k | 51,008 (51,006 searchable) | 168 MB | Generated corpus (`/tmp/bloodgrep-corpus`); see `bench/gen_corpus.py` (not a git repo) |
| django-real | 7,109 (5,670 examinable) | 110 MB | Real clone of Django (`/tmp/django`) |

## Results — synthetic-51k corpus (ms, median of 7, `-l` mode)

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|
| Q1 needle `ZQX_NEEDLE_SYMBOL` (6 files) | 4.6 | **4.1** | 436.3 | 313.9 | 1,473.6 | 43.6 | 6.8 |
| Q2 medium regex `fn [a-z_]+_handler` (1,021 files) | **6.3** | 12.9 | 390.3 | 272.7 | 1,546.4 | 80.4 | 39.7 |
| Q3 ubiquitous `compute_total` (51,006 files) | **118.1** | 322.8 | 418.0 | 809.8 | 1,324.8 | 1,900.9 | 1,752.4 |
| Q4 no literal `[0-9]{4}` (51,006 files) | **115.0** | 316.7 | 441.6 | 760.7 | 1,389.9 | 2,117.3 | 1,755.7 |
| Q5 fixed `// def fake(` (0 files) | 3.9 | **3.0** | 400.1 | 324.1 | 1,477.6 | 44.9 | 12.0 |

Note: `/tmp/bloodgrep-corpus` is not a git repository, so `git grep`
exited immediately with 0 files (~4 ms) and is omitted from the table.

## Results — real Django corpus (ms, median of 7, `-l` mode)

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | git grep | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|
| Q1 needle `class QuerySet` (4 files) | **4.6** | 7.0 | 194.8 | 94.4 | 393.8 | 70.4 | 16.2 | 7.7 |
| Q2 medium regex `def [a-z_]+_handler` (37 files) | **5.9** | 8.6 | 188.8 | 87.1 | 424.0 | 299.7 | 23.1 | 10.0 |
| Q3 broad `from django` (2,300 files) | **10.7** | 27.5 | 206.3 | 117.3 | 391.0 | 80.3 | 177.4 | 72.5 |
| Q4 no literal `[0-9]{4}` (2,766 files) | **14.3** | 48.5 | 199.6 | 124.9 | 389.5 | 205.4 | 646.9 | 98.1 |
| Q5 common fixed `def get` (468 files) | **6.1** | 11.9 | 198.0 | 124.2 | 436.5 | 71.5 | 61.9 | 21.1 |

## Indexes: build, incremental, and size

| Metric | bloodgrep synthetic | tgrep synthetic | bloodgrep Django | tgrep Django |
|---|---|---|---|---|
| Cold build | **935 ms** | 5,964 ms | **401 ms** | 2,131 ms |
| Re-index, no changes | **205 ms** | 7,020 ms | **92 ms** | 2,185 ms |
| Incremental, 10 files touched | **293 ms** | n/d | **273 ms** | n/d |
| Index size | **6.1 MB** (6,081,953 B) | 133.9 MB (133,901,123 B) | **7.2 MB** (7,184,916 B) | 43.0 MB (42,962,056 B) |

- Cold build is **6.4× faster** than `tgrep` on 51k files and **5.3×
  faster** on Django.
- Index size is **22.0× smaller** than `tgrep` on 51k files and **6.0×
  smaller** on Django.
- No-change incremental re-index is **34.2× faster** on 51k files and
  **23.8× faster** on Django.

## Full output (median of 5; bloodgrep JSON via daemon vs `rg` text)

| Corpus / Query | bloodgrep JSON | rg text |
|---|---|---|
| synthetic Q1 | **4.2 ms** / 1,171 B | 222.0 ms / 516 B |
| synthetic Q2 | **8.8 ms** / 147,307 B | 208.8 ms / 83,722 B |
| Django Q1 | **5.2 ms** / 1,032 B | 70.3 ms / 557 B |
| Django Q2 | **6.3 ms** / 8,904 B | 69.8 ms / 6,954 B |

## Speedups vs `tgrep`

| Corpus / Query | `bg-daemon` vs `tgrep-serve` | `bg-disk` vs `tgrep-disk` |
|---|---|---|
| synthetic Q1 needle | **1.5× faster** (4.6 vs 6.8 ms) | **10.6× faster** (4.1 vs 43.6 ms) |
| synthetic Q2 regex | **6.3× faster** (6.3 vs 39.7 ms) | **6.2× faster** (12.9 vs 80.4 ms) |
| synthetic Q3 ubiquitous | **14.8× faster** (118.1 vs 1,752.4 ms) | **5.9× faster** (322.8 vs 1,900.9 ms) |
| synthetic Q4 no literal | **15.3× faster** (115.0 vs 1,755.7 ms) | **6.7× faster** (316.7 vs 2,117.3 ms) |
| synthetic Q5 fixed | **3.1× faster** (3.9 vs 12.0 ms) | **15.0× faster** (3.0 vs 44.9 ms) |
| Django Q1 needle | **1.7× faster** (4.6 vs 7.7 ms) | **2.3× faster** (7.0 vs 16.2 ms) |
| Django Q2 regex | **1.7× faster** (5.9 vs 10.0 ms) | **2.7× faster** (8.6 vs 23.1 ms) |
| Django Q3 broad | **6.8× faster** (10.7 vs 72.5 ms) | **6.5× faster** (27.5 vs 177.4 ms) |
| Django Q4 no literal | **6.9× faster** (14.3 vs 98.1 ms) | **13.3× faster** (48.5 vs 646.9 ms) |
| Django Q5 fixed | **3.5× faster** (6.1 vs 21.1 ms) | **5.2× faster** (11.9 vs 61.9 ms) |

## Result parity

- **Internal three-way parity (`--no-daemon` == daemon == `--scan`):**
  11/11 queries matched identically on `examined_files`, `total_matches`,
  `total_files`, and every matched line+text:
  - synthetic-51k: `needle` (6/6), `handler` (1,021/1,021), `defpat`
    (0/0), `compute` (102,012/51,006), `nolit` (327,039/51,006),
    `fixed` (0/0).
  - Django: `q1` (7/4), `q2` (73/37), `q3` (9,487/2,300),
    `q4` (24,141/2,766), `q5` (1,620/468).
- **Cross-tool parity:** identical file counts on every query on
  synthetic-51k (`Q1=6, Q2=1,021, Q3=51,006, Q4=51,006, Q5=0`) and on
  Django except known scope differences:
  - Q4 `[0-9]{4}`: `bloodgrep` returns 2,766 files vs `rg`/`tgrep`
    2,770 (excludes 4 `*.min.*` files via the default noise filter;
    `--include-noise` includes them). `grep -r` and `git grep` return
    4,074 because they search hidden and binary files by default.
  - Q3 `from django`: `grep -r` / `git grep` return 2,301 (+1 hidden
    workflow file `.github/workflows/postgis.yml`).

## Historical comparison (Blood 0.0.19 + SQLite, 2026-12-23)

| Metric | Old (0.1.0, SQLite) | New (0.1.2, binary mmap + daemon) |
|---|---|---|
| synthetic-51k cold build | 24,609 ms | **935 ms** (26.3× faster) |
| synthetic-51k index size | 22.5 MB | **6.1 MB** (3.7× smaller) |
| synthetic-51k Q1 needle | 639 ms | **4.6 ms** daemon / **4.1 ms** disk |
| synthetic-51k Q2 regex | 431 ms | **6.3 ms** daemon / **12.9 ms** disk |
| synthetic-51k Q3 ubiquitous | 2,002 ms | **118.1 ms** daemon / **322.8 ms** disk |
| synthetic-51k Q4 no literal | 1,489 ms | **115.0 ms** daemon / **316.7 ms** disk |
| synthetic-51k Q5 fixed | 390 ms | **3.9 ms** daemon / **3.0 ms** disk |
| synthetic-51k `--scan` (Q1–Q5) | 1,470–1,902 ms | **390–442 ms** (beats `rg` on Q3/Q4) |
| Django cold build | 10,754 ms | **401 ms** (26.8× faster) |
| Django Q1 needle | 589 ms | **4.6 ms** daemon / **7.0 ms** disk |
| Django Q4 no literal | 337 ms | **14.3 ms** daemon / **48.5 ms** disk |

## vs CodeGraph (semantic code graph for agents)

Measured 2026-12-24 on the same VM, same methodology (median of 7,
warm cache), against **CodeGraph 1.6.7** (`@colbymchenry/codegraph`,
colbymchenry/codegraph) — a pre-indexed symbol/relationship graph
(tree-sitter AST in SQLite) exposed over MCP + CLI. `spoor` measured is
v0.1.0 (Blood 0.0.22, `--release`). Corpora: the synthetic 51k corpus
and a fresh Django clone (7,138 files); a 10,006-file synthetic variant
was added because CodeGraph did not finish the 51k corpus.

| Metric | spoor | CodeGraph |
|---|---|---|
| Cold index, synthetic-51k | **4,778 ms** | did not finish in 39 min (stopped; partial index 420 MB) |
| Cold index, Django | **2,240 ms** | 77,081 ms |
| Cold index, synthetic-10k | **396 ms** | 101,791 ms |
| No-change re-index / sync, Django | **200 ms** | 2,485 ms |
| Index size, synthetic-51k | **6.1 MB** | ≥420 MB (partial) |
| Index size, Django | **7.2 MB** | 185.9 MB |
| Index size, synthetic-10k | **1.2 MB** | 56.4 MB |
| Search, Django `class QuerySet` / `QuerySet` | **2.5 ms** | 370 ms (per CLI call; Node startup floor) |
| Search, synthetic-10k `compute_total` | **17.5 ms** | 356 ms (per CLI call) |
| Full output, pattern in all 51k files | **6,141 B** (token-budgeted) | no text-search equivalent |
| Full output, Django QuerySet query | **791 B** | query (limit 10) 911 B; explore 8,130 B |

Semantics differ and both are reported honestly: on Django, spoor's
literal search returns the 4 files that define `class QuerySet`;
CodeGraph's symbol query returns 139 files holding a `QuerySet` node
(definitions, subclasses, references) — the 4 are a subset of the 139.
A needle that is a string-literal *value* is found by spoor and not by
CodeGraph (symbol search does not see content); regex/free-text search
exists only in spoor. CodeGraph's graph layer — callers/callees, impact
analysis, call-path context across 30+ languages — has no equivalent in
spoor today; that is a scope difference, not a search-speed result.

## Agent-task eval: MCP against MCP (plan N1, 2026-12-24)

`bench/agent_eval.py` runs six fixed agent tasks on Django through each
tool's own MCP server — no model in the loop; a task passes when the
gathered text contains the facts that answer it. CodeGraph 1.6.7's MCP
server exposes a single tool (`codegraph_explore`), so its MCP arm
answers everything with explore; its CLI (`query`/`callers`/`explore`,
with the per-call Node startup included) is measured as a separate,
labelled arm. Indexing the corpus: spoor 7,184,930 B in 687 ms;
CodeGraph 185,872,613 B in 70,740 ms.

| Task | spoor | CodeGraph MCP | CodeGraph CLI | both |
|---|---|---|---|---|
| def-class (QuerySet) | PASS 1 call, 837 B | PASS 1 call, 8,129 B | fail, 911 B | PASS |
| def-function (get_wsgi_application) | PASS 1 call, 330 B | PASS 1 call, 1,256 B | PASS, 625 B | PASS |
| callers (get_response) | PASS 1 call, 7,794 B | PASS 1 call, 4,149 B | PASS, 10,644 B | PASS |
| explore (understand QuerySet) | fail, 2 calls, 8,729 B | PASS 1 call, 8,129 B | PASS, 8,130 B | PASS |
| text-setting (SILENCED_SYSTEM_CHECKS) | PASS 1 call, 1,719 B | PASS 1 call, 513 B | PASS, 127 B | PASS |
| refs-recall (every QuerySet file) | PASS, recall 1.0, 8,005 B | fail, recall 0.318 | fail, recall 0.045 | PASS |
| **Total** | **5/6, 27,414 B, 7 calls** | **5/6, 30,305 B, 6 calls** | **4/6** | **6/6, 35,543 B** |

What this fixes as targets: spoor's missing piece is the *explore* task —
one call that joins a definition with its uses inside a budget. The bar
from the graph plan: pass it in one call at ≤ 4,065 B (half of
CodeGraph's explore bytes). Definition lookup already passes through
plain search; `find_symbol` must keep that precision while returning
the definition directly, and references must keep recall 1.0.

## Reproducing

```sh
# 1. generate the synthetic corpus (51,006 files)
python3 bench/gen_corpus.py /tmp/bloodgrep-corpus

# 2. a real medium repo, e.g. Django
git clone --depth 1 https://github.com/django/django /tmp/django

# 3. run the benchmark (median of 7, warm cache, -l mode)
BLOODGREP_BIN=./bloodgrep TGREP_BIN=tgrep \
  python3 bench/bench_popular.py raw_results.json \
    --synth /tmp/bloodgrep-corpus --django /tmp/django
```

Configuration is by flag or environment variable (`BLOODGREP_BIN`,
`TGREP_BIN`, `BENCH_SYNTH_DIR`, `BENCH_DJANGO_DIR`). `bench/parity.py`
compares `bloodgrep` indexed mode against `--scan` over
`bench/queries-*.tsv`.
