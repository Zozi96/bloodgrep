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

## spoor v0.3.0 4-Axis Benchmark Results

Measured **2026-12-24** via [`bench/bench_v03.py`](bench/bench_v03.py)
(**0 LLM tokens**, deterministic generated polyglot corpora `.py`/`.rs`/`.ts`/`.go`/`.java`,
isolated `SPOOR_CACHE_DIR` and `SPOOR_RUNTIME_DIR`, median of 7 runs after 1 warmup).
Axes 1 & 2 below were measured on `feat/v0.3-roadmap` commit **`ca46f34`**
(pre-integration Wave 4 baseline; binary reports `spoor 0.2.0` prior to the
`mcp-consolidate` version bump to `0.3.0`). Axes 3 & 4 final post-integration
numbers (with `edit_code` enabled and `--post-consolidate` 7-tool MCP schema)
are marked as pending placeholders for the final integrator rerun:

```sh
python3 bench/bench_v03.py ./spoor --post-consolidate --json out.json --markdown out.md
```

### Environment & Installed Tools

- **OS / Arch:** `Linux 6.18.65 (x86_64)`
- **CPU / RAM:** `Intel(R) Xeon(R) CPU @ 2.30GHz` (4 vCPUs), 15.6 GiB RAM
- **spoor:** `spoor 0.2.0` (`ca46f34`, Blood **0.0.22** `--release`; Python `3.12.16`)
- **Installed rivals:** `rg` (ripgrep 14.1.0), `find` (GNU findutils 4.9.0)
- **Not installed (skipped):** `bgrep`, `tgrep`, `fd`, `bfd`, `codegraph`, `graphify`, `codebase-memory-mcp`, `serena`

### Axis 1 — Search, Scan & `find_files` (median ms, uncapped `-l` mode)

| Corpus | Query | `spoor` daemon | `spoor` disk | `spoor --scan` | `rg` | Files (`spoor` / `rg`) |
|---|---|---:|---:|---:|---:|---:|
| `small500` | `Q1_needle` (`ZQX_NEEDLE_SYMBOL`) | 4.51 | **4.05** | 9.70 | 13.42 | 5 / 5 |
| `small500` | `Q2_regex` (`(def\|fn\|function\|func) [a-z_]+_handler`) | **4.55** | 5.04 | 8.58 | 13.75 | 10 / 10 |
| `small500` | `Q3_broad` (`compute_total`) | **6.33** | 8.02 | 9.24 | 16.01 | 500 / 500 |
| `small500` | `Q4_nolit` (`[0-9]{4}`) | **5.97** | 7.73 | 8.58 | 15.66 | 500 / 500 |
| `small500` | `Q5_zero` (`// def fake(`) | 4.13 | **3.50** | 9.10 | 13.44 | 0 / 0 |
| `large7k` | `Q1_needle` (`ZQX_NEEDLE_SYMBOL`) | 4.44 | **3.95** | 40.32 | 43.05 | 5 / 5 |
| `large7k` | `Q2_regex` (`(def\|fn\|function\|func) [a-z_]+_handler`) | **5.26** | 6.10 | 37.46 | 41.31 | 140 / 140 |
| `large7k` | `Q3_broad` (`compute_total`) | **20.07** | 41.83 | 45.28 | 93.87 | 7000 / 7000 |
| `large7k` | `Q4_nolit` (`[0-9]{4}`) | **19.29** | 46.46 | 46.88 | 116.50 | 7000 / 7000 |
| `large7k` | `Q5_zero` (`// def fake(`) | 4.38 | **3.50** | 34.14 | 38.00 | 0 / 0 |

| Corpus | `spoor files` (RAM) | `find` | `fd` | `bfd` |
|---|---:|---:|---:|---:|
| `small500` | 5.53 ms | **5.52 ms** | not installed | not installed |
| `large7k` | 15.08 ms | **10.94 ms** | not installed | not installed |

**JSON `v2` vs `v1` vs `rg -n` (`large7k`, default 2,000-tok `spoor` budget vs unbounded `rg -n`):**

| Query | `v2` (B / tok) | `v1` (B / tok) | Delta `v2` vs `v1` | `rg -n` (B / tok) |
|---|---:|---:|---:|---:|
| `needle_ZQX` | 806 / 202 | 1,530 / 383 | −47.3% | 440 / 110 |
| `regex_handler` | 6,821 / 1,706 | 7,844 / 1,961 | −13.0% | 11,900 / 2,975 |
| `broad_helper_10` | 7,769 / 1,943 | 7,922 / 1,981 | −1.9% | 38,198 / 9,550 |

Notes: on `large7k`, `spoor --scan` beats `rg` on every query (5/5) and
`spoor` daemon/disk hit exact file-count parity against `rg -l` (10/10 across
both corpora). On `needle_ZQX`, compact `spoor.search/v2` cuts JSON overhead
by **47.3%** versus `v1` (`806 B` vs `1,530 B`).

### Axis 2 — Code Graph, Indexing & Live Consistency (`large7k`, 0 LLM tokens)

- **Cold single-pass build:** **392.6 ms** (ADR-0006 limit ≤ 2,000 ms: PASS)
- **Disk footprint:** `base.bgi` 769,040 B + `graph.bgi` 1,207,637 B = **1,976,677 B (1.89 MiB)** (limit ≤ 25 MiB: PASS)
- **User-cache isolation (no `<repo>/.spoor/`):** PASS
- **Parallel `spoor status`:** 40.14 ms
- **Daemon RSS:** `VmRSS` 16,268 kB / `RssAnon` 10,548 kB
- **PipesHub 7-mutation incremental consistency:** **7/7** (all 7 checks match clean `--rebuild`)

| Warm MCP Graph Query | Median (ms) | Min–Max (ms) | Bytes / Tokens | `<5 ms` |
|---|---:|---:|---:|---|
| `explore` | **1.94** | 1.24–4.86 | 833 B / 209 t | PASS |
| `impact` | **1.90** | 1.79–2.64 | 11,393 B / 2,849 t | PASS |
| `call_path` | **1.83** | 1.33–7.83 | 683 B / 171 t | PASS |
| `file_deps_cycles` | **2.33** | 2.16–2.71 | 125 B / 32 t | PASS |
| `dead_code` | **4.48** | 4.23–4.88 | 9,141 B / 2,286 t | PASS |
| `arch_map` | **10.76** | 10.47–11.91 | 6,753 B / 1,689 t | OVER |

### Axis 3 — Structured Edits & Deletion Safety

_Pending Wave 4 integration — run `python3 bench/bench_v03.py ./spoor --post-consolidate` after `edit_code` is merged and overwrite this subsection with the measured output._

| Operation | OK | Latency (ms) | Tokens | Notes |
|---|---|---:|---:|---|
| `rename_dry_run` | TBD | TBD | TBD | pending `edit_code` integration |
| `rename_apply` | TBD | TBD | TBD | pending `edit_code` integration |
| `edit_symbol` | TBD | TBD | TBD | pending `edit_code` integration |
| `atomic_rollback` | TBD | TBD | TBD | pending `edit_code` integration |
| `deletion_dangling_detection` | TBD | TBD | TBD | pending `edit_code` integration |

### Axis 4 — 15-Task MCP Deterministic Eval (incl. `tools/list` schema overhead)

_Pre-consolidation baseline measured on `ca46f34` with `--skip-edits` (11 temporary tools, `21,373 B` / `5,344 tok` schema overhead: **13/15 passed**, 0 failed, 2 skipped, `1,947` output tok + `5,344` schema tok = `7,291` total tok, `215.4 ms`). Pending final post-integration `--post-consolidate` rerun (7 consolidated tools, 15/15 active) — integrator overwrites this table._

| # | Task | Pre-consolidate (`ca46f34`, `--skip-edits`) | Tokens | ms |
|---:|---|---|---:|---:|
| 1 | search needle (v2) | PASS | 211 | 6.52 |
| 2 | search regex + glob | PASS | 180 | 3.19 |
| 3 | search context (-C 1) | PASS | 96 | 7.80 |
| 4 | search multiline (-U) | PASS | 103 | 2.39 |
| 5 | search boolean expr | PASS | 80 | 2.40 |
| 6 | search near-miss | PASS | 89 | 5.51 |
| 7 | find_files (daemon RAM) | PASS | 48 | 1.63 |
| 8 | read_code (symbol + hash) | PASS | 77 | 1.87 |
| 9 | graph explore | PASS | 385 | 6.47 |
| 10 | graph impact (N-hop) | PASS | 230 | 13.60 |
| 11 | graph call_path | PASS | 238 | 1.11 |
| 12 | graph file_deps (cycles) | PASS | 52 | 6.74 |
| 13 | workspace_changes (dangling) | PASS | 158 | 156.22 |
| 14 | edit_code (rename dry-run) | SKIPPED (`--skip-edits`) | 0 | 0.00 |
| 15 | edit_code (edit_symbol) | SKIPPED (`--skip-edits`) | 0 | 0.00 |

## v0.2.0 agent benchmarks (§6)

Measured **2026-12-24** on Linux x86-64 with `spoor 0.2.0` (`6a7bedd`,
Blood **0.0.22** `--release`) against `spoor v0.1.0` (`29fad17`, built
with the same Blood 0.0.22 toolchain on this VM) and `ripgrep 14.1.0`
(`rg`), via `bench/bench_v020.py`. Corpora: real Django (`bb4be85`,
7,109 files) and `synth51k` (`bench/gen_corpus.py`, 51,006 `.rs` files).

### Recall@budget — ranked vs walk (definitions)

**Django (Python)** — `bench/recall.py` across 3 seeds × 60 names
(each defined once and used in ≥ 10 files; ground truth from Python `ast`):

| Sample | Budget 500 tok | Budget 1,000 tok | Budget 2,000 tok |
|---|---|---|---|
| seed 1 | **60/60 (100%)** vs walk 18/60 (30%) | **60/60 (100%)** vs walk 22/60 (36%) | **60/60 (100%)** vs walk 33/60 (55%) |
| seed 2 | **59/60 (98%)** vs walk 17/60 (28%) | **59/60 (98%)** vs walk 21/60 (35%) | **59/60 (98%)** vs walk 35/60 (58%) |
| seed 3 | **60/60 (100%)** vs walk 13/60 (21%) | **60/60 (100%)** vs walk 20/60 (33%) | **60/60 (100%)** vs walk 36/60 (60%) |

**`synth51k` (Rust overlay)** — temporary copy with 30 functions defined
once in `src/pkg199/bench_defs.rs` and called across 40 early packages
(`src/pkg000`–`src/pkg039`) plus `tests/bench_calls.rs`:

| Budget | `--order ranked` | `--order walk` |
|---|---|---|
| 500 tok | **30/30 (100.0%)** | 0/30 (0.0%) |
| 1,000 tok | **30/30 (100.0%)** | 0/30 (0.0%) |
| 2,000 tok | **30/30 (100.0%)** | 0/30 (0.0%) |

### Tokens per agent task (10 tasks)

Tokens counted as `ceil(bytes / 4)`. All tasks run on warm daemon; `rg`
and `walk-unlim` (`spoor search --order walk --budget 0 --max-files 0 --max-per-file 0`)
represent raw scanner output:

| # | Task | `rg -n` | `walk-unlim` | `spoor 0.2.0` agent tool(s) |
|---|---|---|---|---|
| 1 | Django `def QuerySet` | 67,748 t (P, 116.6 ms) | 43,372 t (P, 14.7 ms) | `spoor search --json`: 1,968 t (P, 14.9 ms) · `spoor def`: **69 t** (P, 21.1 ms) |
| 2 | Django `def get_wsgi_application` | 593 t (P, 101.6 ms) | 492 t (P, 5.7 ms) | `spoor def`: **72 t** (P, 6.6 ms) |
| 3 | Django `def parse_datetime` | 570 t (P, 88.6 ms) | 498 t (P, 10.7 ms) | `spoor search --json`: 1,074 t (P, 6.3 ms) · `spoor def`: **72 t** (P, 11.8 ms) |
| 4 | Django `explore QuerySet` | 67,748 t (P, 104.9 ms) | 43,372 t (P, 19.0 ms) | `spoor explore`: **503 t** (P, 38.9 ms) |
| 5 | Django `callers get_response` | 8,944 t (P, 78.8 ms) | 5,645 t (P, 9.0 ms) | `spoor callers`: **1,040 t** (P, 15.6 ms) |
| 6 | Django near-miss `getResponce` | 0 t (**F**, 74.2 ms) | 30 t (**F**, 377.7 ms) | `spoor search --json`: **209 t** (**P**, 383.1 ms) |
| 7 | Django text `SILENCED_SYSTEM_CHECKS` | 366 t (P, 91.4 ms) | 400 t (P, 5.3 ms) | `spoor search --json`: 809 t (P, 5.0 ms) |
| 8 | Django 3-query batch (`QuerySet`, `get_wsgi_application`, `parse_datetime`) | 68,910 t / 3 calls (P, 228.8 ms) | — | `spoor search --also`: **1,941 t / 1 call** (P, 17.2 ms) |
| 9 | Django session repeat (`QuerySet`) | 67,748 t (P, 79.3 ms) | — | MCP turn 1: 1,968 t (P, 21.9 ms) · turn 2 (`seen=refs`): 1,976 t (P, 11.3 ms; `in_context_matches > 0`, refilled budget with new files) |
| 10 | `synth51k` survey `fn [a-z_]+_handler` | 23,228 t (P, 228.7 ms) | 27,343 t (P, 15.4 ms) | `spoor search --json`: **1,980 t** (P, 12.7 ms, ranked + rollup) |

Note on tasks 3 & 7: for small needles whose raw `rg` output is under ~600
tokens, JSON contract metadata (`schema`, match `id`s, `freshness`,
`usage`) adds fixed overhead (`spoor def` drops task 3 down to **72 t**).
On task 9, `seen=refs` replaces unchanged lines with references and spends
the freed budget showing additional unseen files from the 330 matched files.

### Final N1→N4 MCP 6-task eval (Django `bb4be85`)

`bench/agent_eval.py --spoor-only` on `spoor 0.2.0` (`6a7bedd`, index
`7,184,942 B` in `613 ms`):

| Task | Tool | Result | Bytes | Time (ms) |
|---|---|---|---:|---:|
| def-class (`QuerySet`) | `find_symbol` | PASS, 1 call | 404 B | 292 ms¹ |
| def-function (`get_wsgi_application`) | `find_symbol` | PASS, 1 call | 410 B | 3 ms |
| callers (`get_response`) | `find_references(mode=callers)` | PASS, 1 call | 4,464 B | 10 ms |
| explore (`QuerySet`) | `explore` | PASS, 1 call | **2,269 B** | 34 ms |
| text-setting (`SILENCED_SYSTEM_CHECKS`) | `search_code` | PASS, 1 call | 1,849 B | 5 ms |
| refs-recall (`QuerySet`) | `search_code(files_with_matches=true)` | PASS, 1 call, r=1.0 | 2,223 B | 15 ms |
| **Total** | **7 MCP tools** | **6/6** | **11,619 B, 6 calls** | **359 ms** |

1. Includes first-call daemon startup and attach on the freshly copied workdir.

### Guardrails: `spoor 0.2.0` (`6a7bedd`) vs `v0.1.0` (`29fad17`, same VM & Blood 0.0.22)

| Guardrail | `v0.1.0` | `v0.2.0` | Delta | Limit | Status |
|---|---|---|---|---|---|
| Index size — Django | 7,184,930 B | 7,184,930 B | **+0.0%** | ≤ +20% | PASS |
| Index size — `synth51k` | 6,081,959 B | 6,081,959 B | **+0.0%** | ≤ +20% | PASS |
| Cold build — Django | 414.8 ms | **368.1 ms** | −11.3% | ≤ +15% | PASS |
| Cold build — `synth51k` | 957.7 ms | **943.4 ms** | −1.5% | ≤ +15% | PASS |
| No-change re-index — Django | 98.3 ms | **91.3 ms** | −7.1% | ≤ 250 ms | PASS |
| No-change re-index — `synth51k` | 217.0 ms | **208.7 ms** | −3.8% | ≤ 250 ms | PASS |
| Daemon idle `VmRSS` (`RssAnon`) | 4,244 kB (1,192 kB) | 5,088 kB (1,284 kB) | **+844 kB** (+92 kB) | ≤ +1 MB | PASS |
| 3-way parity (`daemon == disk == scan`) | — | **10/10 identical** | 0 divergences | 0 | PASS |
| Live edit freshness (Django add / delete) | — | **found 5.1 ms / gone 7.3 ms** | — | live | PASS |
| C6 `SessionStart` hot map (Django) | — | **389 B (98 tok), 7.4 ms** | — | < 250 tok | PASS |
| C6 `PreToolUse` fan-out (`QuerySet` edit) | — | **149 B (`allow`), 7.3 ms** | — | never blocks | PASS |
| C6 `PreToolUse` body edit (unchanged sig) | — | **0 B (silent), 3.3 ms** | — | silent | PASS |

**Interleaved A/B `search -l` latency (9 alternating runs each, warm cache, `--budget 0 --max-files 0 --max-per-file 0`):**

| Corpus / Query | `v0.1.0` (ms) | `v0.2.0` (ms) | Delta | Files | Status |
|---|---:|---:|---:|---:|---|
| Django Q1 `class QuerySet` | 5.18 | **5.09** | −1.7% | 4 | PASS |
| Django Q2 `def [a-z_]+_handler` | 6.82 | **6.24** | −8.5% | 37 | PASS |
| Django Q3 `from django` | 12.61 | **12.51** | −0.8% | 2,300 | PASS |
| Django Q4 `[0-9]{4}` | 17.47 | 18.16 | +3.9% | 2,766 | PASS |
| Django Q5 `-F def get` | 6.38 | **6.32** | −0.9% | 468 | PASS |
| `synth51k` Q1 `ZQX_NEEDLE_SYMBOL` | 4.38 | **4.35** | −0.7% | 6 | PASS |
| `synth51k` Q2 `fn [a-z_]+_handler` | 7.22 | **7.10** | −1.7% | 1,021 | PASS |
| `synth51k` Q3 `compute_total` | 115.44 | **111.41** | −3.5% | 51,006 | PASS |
| `synth51k` Q4 `[0-9]{4}` | 133.60 | **117.39** | −12.1% | 51,006 | PASS |
| `synth51k` Q5 `-F // def fake(` | 4.50 | 4.66 | +3.6% | 0 | PASS |

*(All 10 queries meet the ±5% guardrail after `6a7bedd` fast-pathed plain `-l` output, preallocated `encode_found()`, and skipped zero-result `explain()` on plain `-l`.)*

## Language compatibility (tier-1 expansion, 2026-12-24)

Measured **2026-12-24** on the same Linux x86-64 VM as the rest of this
file, with `spoor` built from post-v0.2.0 `main` plus this pass (Blood
**0.0.22** `--release`). Corpora are `--depth 1` clones of the most popular
and heaviest frameworks in each language, kept outside the repo. Cold
build is one timed `index --no-daemon` after deleting `.spoor/`; no-op
re-index is the median of 3. Searches are the median of 7 runs (5 on the
corpora with ≥ 16k files: ASP.NET Core, Next.js, Kubernetes, Linux, LLVM)
after 1 warmup, in `-l` mode through the daemon with the default output
caps; the file totals per query were counted separately without caps
(`--max-files 0 --budget 0`). Symbols: 3 real, emblematic symbols per
corpus, checked beforehand against `grep` as ground truth, looked up with
`spoor def` (and `spoor refs` for one per corpus). The symbol layer works
at query time, so these language families add nothing to the index (+0 B).

### Corpora by language

| Language | Framework | Repo | Files (total / examinable) | Corpus size |
|---|---|---|---|---|
| PHP | Laravel | `laravel/framework` | 3,556 / 3,441 | 27.8 MB |
| C# | ASP.NET Core | `dotnet/aspnetcore` | 17,844 / 16,266 | 212.4 MB |
| TypeScript | Next.js | `vercel/next.js` | 37,794 / 34,710 | 166.4 MB |
| Go | Kubernetes | `kubernetes/kubernetes` | 32,123 / 31,604 | 290.2 MB |
| Rust | Tokio | `tokio-rs/tokio` | 900 / 881 | 6.7 MB |
| Python | FastAPI | `fastapi/fastapi` | 3,306 / 3,264 | 36.0 MB |
| C | Linux kernel | `torvalds/linux` | 98,358 / 98,096 | 1,704.1 MB |
| C++ | LLVM | `llvm/llvm-project` | 196,153 / 194,628 | 2,521.1 MB |
| Bash | Bash-it | `Bash-it/bash-it` | 500 / 473 | 2.3 MB |
| PowerShell | PowerShell | `PowerShell/PowerShell`¹ | 4,579 / 4,322 | 69.3 MB |
| Ruby | Rails | `rails/rails` | 5,083 / 4,973 | 43.0 MB |
| Blood | Blood (language repo) | `anomalyco/blood` | 7,441 / 7,378 | 226.9 MB |
| Python | Django² | `django/django` | 7,109 / 5,670 | 110 MB |

1. The PowerShell repository is `PowerShell/PowerShell`; `microsoft/PowerShell` does not exist.
2. Reused row, not re-measured: figures already published in this file (see [Corpora](#corpora)).

### Index and search per corpus

The query is in parentheses. Needle and broad queries are fixed strings
(`-F`); medium queries are regexes.

| Corpus | Cold build | No-op re-index | Index size (% of corpus) | Needle (ms · files) | Medium regex (ms · files) | Broad (ms · files) |
|---|---|---|---|---|---|---|
| Laravel | 486.1 ms | 53.1 ms | 2,771,403 B (10.0%) | 3.18 ms · 6 (`InteractsWithConsole`) | 7.49 ms · 963 (`function (get\|set)[A-Z][a-zA-Z]*\(`) | 8.89 ms · 2,934 (`namespace Illuminate`) |
| ASP.NET Core | 2,478.5 ms | 270.5 ms | 12,596,227 B (5.9%) | 2.73 ms · 11 (`class WebApplication`) | 20.51 ms · 4,484 (`public (async )?(Task\|void) [A-Z]`) | 22.68 ms · 11,086 (`Microsoft.AspNetCore`) |
| Next.js | 3,546.3 ms | 1,205.2 ms | 18,051,497 B (10.8%) | 3.21 ms · 1 (`class NextServer`) | 37.17 ms · 5,298 (`export (async )?function [a-zA-Z]+`) | 5.27 ms · 747 (`next/dist`) |
| Kubernetes | 6,164.5 ms | 620.9 ms | 26,740,693 B (9.2%) | 24.25 ms · 1 (`type Kubelet struct`) | 27.99 ms · 4,621 (`func \([a-z]+ \*?[A-Z][a-zA-Z]+\) [A-Z]`) | 44.78 ms · 19,514 (`k8s.io/`) |
| Tokio | 298.4 ms | 9.4 ms | 1,136,590 B (16.9%) | 2.97 ms · 2 (`pub struct Runtime`) | 2.74 ms · 83 (`pub async fn [a-z_]+`) | 3.36 ms · 503 (`tokio::`) |
| FastAPI | 825.4 ms | 46.1 ms | 6,047,917 B (16.8%) | 4.6 ms · 2 (`class FastAPI`) | 4.34 ms · 537 (`async def [a-z_]+\(`) | 5.21 ms · 1,009 (`from fastapi`) |
| Linux kernel | 30,894.4 ms | 994.8 ms | 117,800,780 B (6.9%) | 7.83 ms · 11 (`struct task_struct {`) | 11.56 ms · 2,264 (`EXPORT_SYMBOL\([a-z_]+\)`) | 705.25 ms · 42,323 (`#include <linux/`) |
| LLVM | 37,895.6 ms | 2,890.8 ms | 148,725,444 B (5.9%) | 18.95 ms · 454 (`class Module`) | 12,504.73 ms · 4,906 (`^[A-Za-z_]+::[A-Za-z_]+\(`) | 197.07 ms · 12,389 (`llvm::`) |
| Bash-it | 97.8 ms | 20.7 ms | 840,774 B (37.1%) | 2.74 ms · 2 (`set_xterm_title`) | 3.34 ms · 176 (`^function [a-z_]+`) | 2.95 ms · 154 (`bash-it`) |
| PowerShell | 1,620.1 ms | 58.1 ms | 6,024,646 B (8.7%) | 2.73 ms · 1 (`function Get-ChildMergeCommit`) | 5.91 ms · 121 (`function [A-Z][a-z]+-[A-Z]`) | 4.06 ms · 256 (`param(`) |
| Rails | 939.9 ms | 91.6 ms | 5,925,456 B (13.8%) | 2.62 ms · 2 (`class Application < Engine`) | 6.59 ms · 239 (`def (create\|build)_[a-z_]+`) | 4.97 ms · 1,333 (`ActiveRecord`) |
| Blood | 3,387.1 ms | 83.3 ms | 15,510,125 B (6.8%) | 2.81 ms · 1 (`pub struct Submatch`) | 11.41 ms · 2,111 (`pub fn [a-z_]+\(`) | 11.79 ms · 5,648 (`std.`) |
| Django³ | 368.1 ms | 91.3 ms | 7,184,930 B | 4.6 ms · 4 (`class QuerySet`) | 5.9 ms · 37 (`def [a-z_]+_handler`) | 10.7 ms · 2,300 (`from django`) |

3. Previously published figures, not from this run: cold build, no-op re-index and index size come from the v0.2.0 guardrails above; searches are the `bg-daemon` column of the historical Django table below (`bloodgrep` 0.1.2).

### Symbol verdicts

Totals are the definitions `spoor def` reports for each name; "solid" and
"low" are its confidence levels.

| Language | Before this pass | After | Evidence |
|---|---|---|---|
| Python | Tier 1 since v0.2.0 | Unchanged | 3/3 solid before and after, same totals: `FastAPI` 1, `APIRouter` 1, `Depends` 2 |
| Go | Tier 1 since v0.2.0 | Unchanged | 3/3 solid before and after, same totals: `Kubelet` 3, `Scheduler` 3, `DeploymentController` 2 |
| Rust | Tier 1 since v0.2.0 | Unchanged | 3/3 solid before and after, same totals: `Runtime` 2, `TcpListener` 1, `Semaphore` 5 |
| Ruby | Tier 1 since v0.2.0 | Unchanged | 3/3 solid before and after, same totals: `Application` 14, `Migration` 36, `Engine` 12 |
| PHP | Tier 1 since v0.2.0 | Unchanged | 3/3 solid before and after, same totals: `Application` 4, `Container` 2, `Request` 3 |
| JavaScript / TypeScript (Next.js) | Tier 1 since v0.2.0 | Unchanged | 3/3 solid before and after, same totals: `NextServer` 2, `NextRequest` 1, `NextResponse` 2 |
| Blood | Tier 1 since v0.2.0 | Unchanged | 3/3 solid before and after, same totals: `Submatch` 1, `LineMatch` 1, `FileSpan` 1 |
| C# | Tier 2 generic (low) | **Tier 1 (added in this pass)** | 3/3 low → 3/3 solid; totals `WebApplication` 1 → 2, `HttpContext` 1 → 1, `KestrelServer` 1 → 2 (methods and constructors now count) |
| C | Tier 2 generic (low) | **Tier 1 (added in this pass)** | 3/3 low → 3/3 solid; totals unchanged: `task_struct` 9, `inode` 2, `file_operations` 2 |
| C++ | Tier 2 generic (low) | **Tier 1 (added in this pass)** | Expected file found for 0/3 → 3/3, now solid; totals `Module` 14 → 25, `Function` 27 → 67, `Pass` 6 → 16⁴ |
| Bash | Tier 2 generic (low), next-line-brace functions missed | **Tier 1 (added in this pass)** | 2/3 low → 3/3 solid; totals `set_xterm_title` 1 → 1, `mkvenv` 1 → 1, `cite` 0 → 1 (`cite` was missed) |
| PowerShell | Not mapped at all; hyphenated names rejected with a usage error | **Tier 1 (added in this pass)** | 0/3 (usage error) → 3/3 solid; totals now `Append-Path` 1, `Install-Wix` 1, `Get-ChildMergeCommit` 1 |

4. The generic patterns took the export macro as the name (`class LLVM_ABI Module` was read as a class called `LLVM_ABI`), so the real definitions were missed. The baseline check for `Pass` used the wrong path, `llvm/include/llvm/IR/Pass.h`, which does not exist; the real file is `llvm/include/llvm/Pass.h`, and the baseline missed the definition there too.

`spoor refs`, one symbol per corpus, classified by kind:

| Language | Symbol | Total | By kind |
|---|---|---:|---|
| PHP | `Application` | 686 | definition 4, call 217, reference 180, import 136, comment 125, string 23, text 1 |
| C# | `HttpContext` | 5,992 | definition 1, call 1, reference 4,609, import 13, comment 492, string 256, text 620 |
| TypeScript | `NextServer` | 27 | definition 2, call 2, reference 4, import 3, comment 7, string 6, text 3 |
| Go | `Kubelet` | 2,520 | definition 3, reference 278, comment 750, string 503, text 986 |
| Rust | `Runtime` | 467 | definition 2, call 1, reference 151, import 42, comment 242, string 2, text 27 |
| Python | `FastAPI` | 14,391 | definition 1, call 1,205, reference 55, import 657, comment 11, string 1,046, text 11,416 |
| C | `task_struct` | 9,108 | definition 9, reference 8,589, import 1, comment 268, string 31, text 210 |
| C++ | `Module` | 13,833 | definition 25, call 110, reference 9,189, import 43, comment 1,213, string 1,529, text 1,724 |
| Bash | `mkvenv` | 1 | definition 1 |
| PowerShell | `Append-Path` | 2 | definition 1, reference 1 |
| Ruby | `Migration` | 691 | definition 36, reference 382, import 8, comment 46, string 90, text 129 |
| Blood | `Submatch` | 233 | definition 1, reference 231, comment 1 |

In PowerShell, invocations have no parentheses, so they count as
`reference`, not `call`.

### Honest notes

- **A regex with no extractable literal degrades to a full scan.** The LLVM medium regex took 12,504.73 ms over 194,628 files, the most extreme case measured. It is not comparable to the index-backed latencies and is published as is.
- **Broad queries on huge repos cost more.** Linux `#include <linux/` matches 42,323 files and takes 705.25 ms through the daemon. The LLVM needle `class Module` is not selective in that monorepo (454 files).
- **Remaining limits** ([ADR-0005 §12](docs/adr/0005-agent-output-contract-and-ranking.md)):
  - C#: members without a body (interface and abstract members) and local functions are not counted.
  - C/C++: macros (`#define`, `SYSCALL_DEFINE*`), operators and destructors are not counted, and since a namespace cannot be told from a class, a namespace-qualified function written `Type::method` may be attributed as a method of that name.
  - PowerShell: class methods are not listed, and invocations without parentheses do not count as calls in `refs`/`callers`.
- **Index size varies with the corpus:** from 5.9% (ASP.NET Core, LLVM) to 37.1% (Bash-it, only 2.3 MB). Eight of the 12 corpora fall between 5.9% and 10.8%; Rails (13.8%), FastAPI (16.8%), Tokio (16.9%) and Bash-it are above that.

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

### Update after N2–N4 and C7 decision (v0.2.0)

Re-run on the same Django commit (`bb4be85`, 7,109 files) with
`bench/agent_eval.py --spoor-only` on `spoor 0.2.0` (`aca4e9b`, Blood
0.0.22 `--release`; index `7,184,930 B` in `599 ms`, **+0 B** over N1;
CodeGraph 1.6.7 baseline above kept as reference):

| Task | Tool used (spoor 0.2.0) | Result | Bytes | Time (cold-start incl. / warm) | vs CodeGraph MCP |
|---|---|---|---:|---:|---|
| def-class (QuerySet) | `find_symbol` | PASS, 1 call | 379 B | 281 ms¹ / 23 ms | 8,129 B (PASS) |
| def-function (get_wsgi_application) | `find_symbol` | PASS, 1 call | 385 B | 3 ms | 1,256 B (PASS) |
| callers (get_response)² | `find_references(mode=callers)` | PASS, 1 call | 4,260 B | 10 ms | 4,149 B (PASS) |
| explore (understand QuerySet) | `explore` | PASS, 1 call | **2,113 B** | 33 ms | 8,129 B (PASS) |
| text-setting (SILENCED_SYSTEM_CHECKS) | `search_code` | PASS, 1 call | 1,717 B | 5 ms | 513 B (PASS) |
| refs-recall (every QuerySet file)³ | `search_code(files_with_matches=true)` | PASS, 1 call, recall 1.0 | 1,863 B | 14 ms | fail (r=0.318) |
| **Total** | **7 MCP tools** | **6/6** | **10,717 B, 6 calls** | **346 ms** | **5/6, 30,305 B, 6 calls** |

1. First call starts and attaches the global daemon on the freshly copied workdir; warm MCP `find_symbol QuerySet` is 23 ms.
2. Django `bb4be85` ground-truth audit: only `django/core/handlers/wsgi.py` (L124) and `django/core/handlers/exception.py` (L43, L56) actually call `get_response(...)`; `base.py` defines it and passes a callback (L39), and `asgi.py` only mentions it in a docstring and calls `get_response_async`. `bench/agent_eval.py` now includes `exception.py` in `gt["get_response_files"]`.
3. Because the task asks to list every file for a rename, `bench/agent_eval.py` uses `files_with_matches=true` (22/22 = 1.000 in 1,863 B). Standalone default full-match `search_code("QuerySet")` without C2 session priming fits 19/22 (0.864) in 7,902 B due to per-line context inside the 2,000-token budget.

`explore("QuerySet")` passed in 1 call at **2,113 B** (8 matched Django files plus definition, well under the ≤ 4,065 B bar and **3.8× smaller** than CodeGraph's 8,129 B). Total bytes across all 6 tasks dropped from 27,414 B (N1, 5/6, 7 calls) to **10,717 B (6/6, 6 calls)**.

#### C7 decision: no `sym.bgi` sidecar in v0.2.0

Query-time N2/N3/N4 CLI latencies (warm daemon, median of 7 on Django `bb4be85`, median of 5 on `synth51k`):

| Corpus / Command | rc | Output bytes | Median (ms) | Min–Max (ms) |
|---|---:|---:|---:|---:|
| Django `def QuerySet` | 0 | 275 | 22.23 | 20.61–25.69 |
| Django `def get_wsgi_application` | 0 | 285 | 5.16 | 4.99–5.65 |
| Django `def Model` | 0 | 3,125 | 40.87 | 39.53–45.51 |
| Django `def save` | 0 | 4,182 | 36.88 | 33.09–39.80 |
| Django `def --outline query.py` | 0 | 7,977 | 6.29 | 5.94–7.20 |
| Django `refs QuerySet` | 0 | 7,996 | 33.65 | 30.69–36.15 |
| Django `callers get_response` | 0 | 4,159 | 15.33 | 13.68–17.78 |
| Django `callers parse_datetime` | 0 | 1,097 | 10.74 | 10.23–11.84 |
| Django `callers save` | 0 | 6,184 | 46.96 | 45.00–50.04 |
| Django `callees parse_datetime` | 0 | 649 | 10.60 | 10.29–11.50 |
| Django `explore QuerySet` | 0 | 2,012 | 29.27 | 27.76–37.03 |
| Django `explore parse_datetime` | 0 | 2,598 | 10.76 | 10.22–11.72 |
| Django `explore get_response` | 0 | 3,994 | 15.67 | 13.68–16.63 |
| Django `explore save` | 0 | 3,911 | 48.71 | 47.43–57.93 |
| synth51k `refs ZQX_NEEDLE_SYMBOL` | 0 | 1,094 | 4.46 | 4.37–4.76 |
| synth51k `explore ZQX_NEEDLE_SYMBOL` | 0 | 972 | 4.87 | 4.67–5.67 |
| synth51k `def compute_total` (51,006 files) | 0 | 6,992 | 649.58 | 629.63–686.70 |
| synth51k `explore compute_total` (51,006 files) | 0 | 2,533 | 619.24 | 608.08–647.51 |

Guardrail snapshot (`spoor 0.2.0` vs `v0.1.0` built with the same Blood 0.0.22 toolchain on this VM): index size Django `7,184,930 B` (+0 B vs N1), synth51k `6,081,959 B` (+6 B vs historical `6,081,953 B`); cold build Django `567.8 ms` (noop `248.0 ms`), synth51k `1,029.8 ms` (noop `272.4 ms`); idle daemon `VmRSS` `5,132 kB` vs `4,316 kB` (`+816 kB`, `RssAnon` `1,284 kB` vs `1,220 kB`, `+64 kB`, within the `+1 MB` cap).

**Decision:** Do **not** build the `sym.bgi` sidecar index in v0.2.0. On real Django every N2/N3/N4 query finishes in 5–49 ms with 0 extra index bytes and zero staleness risk; see [ADR-0005 §15](docs/adr/0005-agent-output-contract-and-ranking.md).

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
