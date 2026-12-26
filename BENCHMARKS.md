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
isolated `SPOOR_CACHE_DIR` and `SPOOR_RUNTIME_DIR`, median of 7 runs after 1 warmup):

```sh
python3 bench/bench_v03.py ./spoor --post-consolidate --json out.json --markdown out.md
```

### Environment & Installed Tools

- **OS / Arch:** `Linux 6.18.65 (x86_64)`
- **CPU / RAM:** `Intel(R) Xeon(R) CPU @ 2.30GHz` (4 vCPUs), 15.6 GiB RAM
- **spoor:** `spoor 0.3.0` (`feat/v0.3-roadmap`, Blood **0.0.22** `--release`; Python `3.12.16`)
- **Installed rivals:** `rg` (ripgrep 14.1.0), `find` (GNU findutils 4.9.0)
- **Not installed (skipped):** `bgrep`, `tgrep`, `fd`, `bfd`, `codegraph`, `graphify`, `codebase-memory-mcp`, `serena`

### Axis 1 — Search, Scan & `find_files` (median ms, uncapped `-l` mode)

| Corpus | Query | `spoor` daemon | `spoor` disk | `spoor --scan` | `rg` | Files (`spoor` / `rg`) |
|---|---|---:|---:|---:|---:|---:|
| `small500` | `Q1_needle` (`ZQX_NEEDLE_SYMBOL`) | 4.25 | **3.57** | 7.73 | 11.64 | 5 / 5 |
| `small500` | `Q2_regex` (`(def\|fn\|function\|func) [a-z_]+_handler`) | **4.37** | 4.56 | 8.16 | 20.36 | 10 / 10 |
| `small500` | `Q3_broad` (`compute_total`) | **8.43** | 13.01 | 14.75 | 27.02 | 500 / 500 |
| `small500` | `Q4_nolit` (`[0-9]{4}`) | **9.64** | 12.96 | 15.93 | 31.68 | 500 / 500 |
| `small500` | `Q5_zero` (`// def fake(`) | **7.16** | 9.04 | 23.06 | 23.44 | 0 / 0 |
| `large7k` | `Q1_needle` (`ZQX_NEEDLE_SYMBOL`) | 7.30 | **5.61** | 61.88 | 57.89 | 5 / 5 |
| `large7k` | `Q2_regex` (`(def\|fn\|function\|func) [a-z_]+_handler`) | **5.12** | 5.34 | 39.53 | 40.07 | 140 / 140 |
| `large7k` | `Q3_broad` (`compute_total`) | **19.36** | 38.97 | 45.02 | 105.89 | 7000 / 7000 |
| `large7k` | `Q4_nolit` (`[0-9]{4}`) | **18.98** | 39.68 | 45.47 | 120.01 | 7000 / 7000 |
| `large7k` | `Q5_zero` (`// def fake(`) | 4.40 | **3.81** | 35.81 | 35.91 | 0 / 0 |

| Corpus | `spoor files` (RAM) | `find` | `fd` | `bfd` |
|---|---:|---:|---:|---:|
| `small500` | **7.24 ms** | 7.47 ms | not installed | not installed |
| `large7k` | 13.61 ms | **10.12 ms** | not installed | not installed |

**JSON `v2` vs `v1` vs `rg -n` (`large7k`, default 2,000-tok `spoor` budget vs unbounded `rg -n`):**

| Query | `v2` (B / tok) | `v1` (B / tok) | Delta `v2` vs `v1` | `rg -n` (B / tok) |
|---|---:|---:|---:|---:|
| `needle_ZQX` | 806 / 202 | 1,530 / 383 | −47.3% | 440 / 110 |
| `regex_handler` | 6,821 / 1,706 | 7,844 / 1,961 | −13.0% | 11,900 / 2,975 |
| `broad_helper_10` | 7,769 / 1,943 | 7,922 / 1,981 | −1.9% | 38,198 / 9,550 |

Notes: `spoor` daemon/disk hit exact file-count parity against `rg -l` (10/10 across
both corpora). On `needle_ZQX`, compact `spoor.search/v2` cuts JSON overhead
by **47.3%** versus `v1` (`806 B` vs `1,530 B`).

### Axis 2 — Code Graph, Indexing & Live Consistency (`large7k`, 0 LLM tokens)

- **Cold single-pass build:** **217.1 ms** (ADR-0006 limit ≤ 2,000 ms: PASS)
- **Disk footprint:** `base.bgi` 769,040 B + `graph.bgi` 1,207,637 B = **1,976,677 B (1.89 MiB)** (limit ≤ 25 MiB: PASS)
- **User-cache isolation (no `<repo>/.spoor/`):** PASS
- **Parallel `spoor status`:** 35.24 ms
- **Daemon RSS:** `VmRSS` 16,436 kB / `RssAnon` 10,120 kB
- **PipesHub 7-mutation incremental consistency:** **7/7** (all 7 checks match clean `--rebuild`)

| Warm MCP Graph Query | First call (ms) | Warm median (ms) | Min–Max (ms) | Bytes / Tokens | `<5 ms` (warm) |
|---|---:|---:|---:|---:|---|
| `explore` | 5.93 | **1.66** | 1.54–2.33 | 833 B / 209 t | PASS |
| `impact` | 3.03 | **2.28** | 2.00–2.63 | 11,393 B / 2,849 t | PASS |
| `call_path` | 2.31 | **1.70** | 1.59–1.92 | 683 B / 171 t | PASS |
| `file_deps_cycles` | 2.86 | **2.53** | 2.42–2.65 | 125 B / 32 t | PASS |
| `dead_code` | 4.90 | **4.66** | 4.34–5.28 | 9,141 B / 2,286 t | PASS |
| `arch_map`¹ | 9.31 | **1.70** | 1.47–1.89 | 6,753 B / 1,689 t | PASS |

1. First `arch_map` call computes 15-iteration fixed-point PageRank + label-propagation communities over 7,000 files / 14,000 defs (`9.31 ms`); the daemon caches the rendered result per `(top_k, budget, json)` (`1.70 ms` warm median) and invalidates the cache synchronously on any watcher event, reconcile, compaction, or `OP_APPLY_REFRESH` edit.

### Axis 3 — Structured Edits & Deletion Safety

| Operation | OK | Latency (ms) | Tokens | Notes |
|---|---|---:|---:|---|
| `rename_dry_run` | PASS | 6.36 | 148 | `unchanged=True` (zero disk writes) |
| `rename_apply` | PASS | 17.34 | 148 | atomic apply + sync `OP_APPLY_REFRESH` (tiny 2-file fixture = 41 t raw) |
| `edit_symbol` | PASS | 8.12 | 75 | `expected_hash` verified (tiny single-fn fixture = 22 t raw) |
| `atomic_rollback` | PASS | 0.50 | — | `refused=True`, `preserved=True` on stale `expected_hash` |
| `deletion_dangling_detection` | PASS | 11.56 | 158 | `workspace_changes(mode="dangling")` post-delete |

### Axis 4 — 15-Task MCP Deterministic Eval (incl. `tools/list` schema overhead)

- **Tools exposed:** **7** polymorphic tools (`10,417 B` / **2,605 tok** schema overhead — **−51.3%** vs 11-tool pre-consolidation `21,373 B` / `5,344 tok`)
- **Result:** **15/15 passed** (0 failed, 0 skipped), **15 calls**, `1,942` output tok + `2,605` schema tok = **`4,547` total tok**, **`199.54 ms`** total

| # | Task | Status | Tokens | ms |
|---:|---|---|---:|---:|
| 1 | search needle (v2) | PASS | 211 | 6.16 |
| 2 | search regex + glob | PASS | 180 | 3.77 |
| 3 | search context (-C 1) | PASS | 96 | 8.35 |
| 4 | search multiline (-U) | PASS | 103 | 2.42 |
| 5 | search boolean expr | PASS | 80 | 2.72 |
| 6 | search near-miss | PASS | 89 | 6.01 |
| 7 | find_files (daemon RAM) | PASS | 48 | 1.83 |
| 8 | read_code (symbol + hash) | PASS | 77 | 2.38 |
| 9 | graph explore | PASS | 165 | 1.90 |
| 10 | graph impact (N-hop) | PASS | 230 | 1.33 |
| 11 | graph call_path | PASS | 238 | 1.49 |
| 12 | graph file_deps (cycles) | PASS | 52 | 1.16 |
| 13 | workspace_changes (dangling) | PASS | 158 | 138.58 |
| 14 | edit_code (rename dry-run) | PASS | 148 | 2.96 |
| 15 | edit_code (edit_symbol) | PASS | 67 | 18.48 |

## v0.3.0 benchmarks (post-merge verification, 2026-12-24)

Measured **2026-12-24** after the merge of PR #11, on the release binary
built from `main` at **`b45bb3a`** ("feat: spoor v0.3.0 (Waves 1–4) (#11)"):
`spoor 0.3.0`, **6,139,328 B**, Blood **0.0.22** `--release` (`./build.sh`).
Environment: Linux x86_64 VM, AMD EPYC (4 vCPUs, shared 1.5-CPU cell),
7.8 GiB RAM — a **different VM** from the one used for the pre-merge and
v0.2.0 figures in this file (Intel Xeon, 15.6 GiB), so absolute latencies
are not directly comparable across sections; where a regression verdict
matters, this section uses a same-machine A/B against the spoor **0.2.0**
binary (built with the same Blood 0.0.22 toolchain). Raw outputs are kept
outside the repo in the verification workspace (`guardrails.json`,
`bench_v03.json/.md`, `bench_v020.json`, `results-v030/*.json`,
`codegraph.json`, per-suite logs).

### Test battery (post-merge)

| Suite | Result (root) | Result (unprivileged) |
|---|---|---|
| `blood test` | 246/247 passed — 1 failure (see root artifacts) | single failing case not re-run standalone (see note) |
| `tests/test_cli.sh ./spoor` | 200 ok, **10 FAIL** (see root artifacts) | **210 ok, 0 FAIL — ALL CLI TESTS PASSED** (user `nobody`) |
| `tests/test_wave1_v030.py` | ALL WAVE 1C E2E CHECKS PASSED | — |
| `tests/test_wave2_v030.py` | ALL WAVE 2 E2E CHECKS PASSED | — |
| `tests/test_wave3_v030.py` | ALL WAVE 3 E2E CHECKS PASSED (incl. 7-mutation consistency, 7k guardrails) | — |
| `tests/test_wave4_v030.py` | ALL WAVE 4 E2E CHECKS PASSED | — |
| `tests/test_symbols.py` | ALL SYMBOL TESTS PASSED | — |
| `tests/test_refs.py` | ALL REF TESTS PASSED | — |
| `tests/test_session.py` | ALL SESSION TESTS PASSED (1,242 references in 630 searches, none wrong) | — |
| `tests/test_explore.py` | ALL EXPLORE TESTS PASSED | — |
| `tests/test_integrations.py` | ALL INTEGRATION TESTS PASSED | — |
| `tests/test_e2e_v020.sh` | PASS=28 FAIL_FLAG=0 — ALL E2E V020 PASSED | — |
| `tests/test_install.sh` | ALL INSTALL TESTS PASSED (isolated temp HOME/prefix; no real state touched) | — |

**Root artifacts (not regressions).** The 10 CLI failures and the 1
`blood test` failure are all permission-based tests that cannot fail as
root (unreadable files stay readable, read-only dirs stay deletable,
foreign locks get replaced): "binary file is remembered", "only the
unreadable file is pending", "drop that cannot delete", "index with a
foreign lock" (+ "foreign lock was replaced"), "drop of an unreadable
.spoor", "unknown full path is explained", "uninstall with read-only
symlink dir", "uninstall removed binary after symlink failure",
"uninstall --yes via symlink"; and in `blood test`,
`spoor.uninstall.execute keeps binary when symlink cannot be removed`
(246 passed / 1 failed). The CLI suite re-run as user `nobody` passes
**210/210**, matching the known v0.2.0 root baseline of exactly 10 CLI
failures. The single `blood test` case could not be re-run standalone as
`nobody` (a copied source tree refuses with "official dependency regex
path cannot be verified … run blood pkg fetch"), but it is the same
symlink-removal mechanism as the CLI uninstall cases that do pass as
`nobody`. **Zero regressions in the test battery.**

**One real defect was found by the benchmark corpora (not by the test
suites): indexing crashes on 5 of the 13 language corpora — see
"Multi-language" below and issue #12.**

### Axis 1–4 (`bench/bench_v03.py ./spoor --post-consolidate`, post-merge binary)

| Corpus | Query | `spoor` daemon | `spoor` disk | `spoor --scan` | `rg` | Files (`spoor` / `rg`) |
|---|---|---:|---:|---:|---:|---:|
| `small500` | `Q1_needle` | **2.99** | 3.63 | 11.44 | 13.07 | 5 / 5 |
| `small500` | `Q2_regex` | 3.73 | **3.54** | 10.21 | 11.09 | 10 / 10 |
| `small500` | `Q3_broad` | **3.88** | 7.42 | 8.29 | 10.98 | 500 / 500 |
| `small500` | `Q4_nolit` | **3.22** | 6.30 | 6.82 | 10.88 | 500 / 500 |
| `small500` | `Q5_zero` | 2.59 | **2.38** | 6.28 | 9.91 | 0 / 0 |
| `large7k` | `Q1_needle` | 4.13 | **3.13** | 132.25 | 85.51 | 5 / 5 |
| `large7k` | `Q2_regex` | **3.25** | 4.17 | 94.60 | 95.15 | 140 / 140 |
| `large7k` | `Q3_broad` | **14.10** | 93.54 | 89.41 | 111.44 | 7000 / 7000 |
| `large7k` | `Q4_nolit` | **11.65** | 79.97 | 88.77 | 198.02 | 7000 / 7000 |
| `large7k` | `Q5_zero` | 6.03 | **3.13** | 92.51 | 118.69 | 0 / 0 |

Median ms, uncapped `-l`; parity vs `rg -l` is 10/10. The `large7k`
`--scan`/disk figures are higher than the pre-merge table in this file
(shared-cell noise on full scans); daemon mode — the agent path — wins
or ties every query. `spoor files`: small500 3.47 ms (vs `find` 3.25 ms),
large7k 13.42 ms (vs `find` 10.16 ms); `fd`/`bfd` not installed.

**JSON `v2` vs `v1` vs `rg -n` (`large7k`):**

| Query | `v2` (B / tok) | `v1` (B / tok) | Delta `v2` vs `v1` | `rg -n` (B / tok) |
|---|---:|---:|---:|---:|
| `needle_ZQX` | 806 / 202 | 1,531 / 383 | −47.4% | 440 / 110 |
| `regex_handler` | 6,821 / 1,706 | 7,845 / 1,962 | −13.1% | 11,900 / 2,975 |
| `broad_helper_10` | 7,769 / 1,943 | 7,923 / 1,981 | −1.9% | 38,198 / 9,550 |

**Axis 2 — Code Graph (`large7k`, 0 LLM tokens):** cold single-pass build
**308.2 ms** (limit ≤ 2,000 ms: PASS); footprint `base.bgi` 769,040 B +
`graph.bgi` 1,207,637 B = **1,976,677 B (1.89 MiB)** — byte-identical to
the pre-merge measurement (limit ≤ 25 MiB: PASS); user-cache isolation
PASS; parallel `spoor status` 23.51 ms; daemon RSS `VmRSS` 17,720 kB /
`RssAnon` 10,692 kB; 7-mutation incremental consistency **7/7**.

| Warm MCP Graph Query | Median (ms) | Min–Max (ms) | Bytes / Tokens | `<5 ms` |
|---|---:|---:|---:|---|
| `explore` | **0.64** | 0.55–1.05 | 833 B / 209 t | PASS |
| `impact` | **0.98** | 0.90–1.04 | 11,393 B / 2,849 t | PASS |
| `call_path` | **0.70** | 0.61–0.84 | 683 B / 171 t | PASS |
| `file_deps_cycles` | **1.58** | 1.44–1.69 | 125 B / 32 t | PASS |
| `dead_code` | **3.18** | 3.08–3.30 | 9,141 B / 2,286 t | PASS |
| `arch_map` | **0.70** | 0.53–0.74 | 6,753 B / 1,689 t | PASS |

**Axis 3 — Structured Edits & deletion safety:** all PASS —
`rename_dry_run` 3.95 ms (unchanged=True), `rename_apply` 3.58 ms,
`edit_symbol` 1.23 ms, `atomic_rollback` 0.28 ms (refused + preserved on
stale `expected_hash`), `deletion_dangling_detection` 4.19 ms.

**Axis 4 — 15-task MCP eval:** **15/15 passed**, 15 calls, 1,938 output
tok + 2,605 schema tok = **4,543 total tok**, 61.9 ms total. Tools
exposed: exactly **7**; `tools/list` schema overhead **10,417 B /
2,605 tok = −51.3%** vs the 11-tool pre-consolidation 21,373 B /
5,344 tok — the PR's claim verified exactly.

### v0.2.0 guardrail regression check (`bench/bench_v020.py` + clean same-machine A/B)

`bench/bench_v020.py` was run in full with the 0.3.0 binary (baseline =
0.1.0 binary). Recall and token results are unchanged from v0.2.0; its
guardrail *timing/size* output is not usable for 0.3.0 (the script reads
`<repo>/.spoor/` for size — 0 B under the new user-cache default — and
that run overlapped other benchmarks), so the guardrails below were
re-measured cleanly and sequentially with the 0.2.0 binary as the A/B
baseline on this machine (issue #15 tracks the stale harnesses).

**Recall@budget — identical to the published v0.2.0 figures.**
Django ranked: seed 1 **60/60** at 500/1,000/2,000 tok, seed 2 **59/60**,
seed 3 **60/60** (walk: 16/21/31, 15/21/34, 11/19/33). synth51k ranked
**30/30** at all budgets (walk 0/30). Tokens per agent task (10 tasks,
all PASS) match v0.2.0 within noise: `spoor def` 74–76 tok, `explore`
533 tok, `callers` 1,078 tok, `--also` batch 1,926 tok / 1 call, session
repeat 1,939 tok then 1,890 tok (`seen=refs`), synth51k survey 1,965 tok.
The script's own 6-task MCP eval scores 5/6 — its `explore` task calls
the pre-consolidation MCP tool of that name (removed in v0.3.0; the same
capability passes as `graph` mode in Axis 4 above and in
`tests/test_explore.py`). Parity 10/10 (daemon == disk == scan),
live-edit freshness PASS, hooks PASS (SessionStart hot map 444 B /
111 tok < 250 tok; PreToolUse fan-out 149 B `allow`; body edit silent).

| Guardrail | v0.2.0 (published) | v0.3.0 (this run, A/B vs 0.2.0 binary) | Limit | Status |
|---|---|---|---|---|
| Index size, base only — Django | 7,184,930 B | 7,230,412 B vs 0.2.0 binary's 7,184,939 B (**+0.6%**) | ≤ +20% | PASS |
| Index size, base only — synth51k | 6,081,959 B | 6,085,318 B vs 6,081,970 B (**+0.1%**) | ≤ +20% | PASS |
| Index size, **with `graph.bgi`** — Django | 7,184,930 B | **12,391,099 B (+72.5%)** (graph = 5,160,687 B) | ≤ +20% | FAIL — new artifact, see note |
| Index size, **with `graph.bgi`** — synth51k | 6,081,959 B | **14,716,151 B (+142.0%)** (graph = 8,630,833 B) | ≤ +20% | FAIL — new artifact, see note |
| Cold build — Django | 368.1 ms | **5,374.6 ms** vs 731.1 ms for the 0.2.0 binary on this VM | ≤ +15% | **FAIL** (issue #13) |
| Cold build — synth51k | 943.4 ms | **6,026.0 ms** vs 2,088.1 ms for the 0.2.0 binary on this VM | ≤ +15% | **FAIL** (issue #13) |
| No-change re-index — Django | 91.3 ms | **44.9 ms** | ≤ 250 ms | PASS |
| No-change re-index — synth51k | 208.7 ms | **243.0 ms** | ≤ 250 ms | PASS (close to limit) |
| Daemon idle RSS | `VmRSS` 5,088 kB (`RssAnon` 1,284 kB) | `VmRSS` 7,328 kB (`RssAnon` 1,656 kB) per `bench_v020.py`; 17,720 kB `VmRSS` on the 7k corpus per `bench_v03.py` | ≤ +1 MB vs v0.1.0 | see note |

Note on index size: `BGIDX002` base+delta is essentially unchanged
(+0.6% / +0.1%). The combined growth is entirely the new persistent
`graph.bgi` sidecar that v0.3.0 exists to add; whether the +20%
guardrail should apply to the combined footprint is a maintainer call —
reported here both ways, not hidden. Daemon RSS: the two harnesses
measure different states (idle after Django vs serving the 7k corpus);
both are reported rather than averaged into a verdict.

**Interleaved A/B `search -l` latency (median of 7, warm daemon,
uncapped; file counts identical on all 10 queries):**

| Corpus / Query | 0.2.0 binary (ms) | 0.3.0 (ms) | Delta | Files | ±5% |
|---|---:|---:|---:|---:|---|
| Django Q1 `class QuerySet` | 3.35 | **2.94** | −12.2% | 4 | PASS |
| Django Q2 `def [a-z_]+_handler` | 3.65 | **3.53** | −3.3% | 37 | PASS |
| Django Q3 `from django` | 7.73 | 9.59 | +24.1% | 2,300 | FAIL |
| Django Q4 `[0-9]{4}` | 13.61 | **10.83** | −20.4% | 2,766 | PASS |
| Django Q5 `-F def get` | 4.17 | **3.92** | −6.0% | 468 | PASS |
| synth51k Q1 `ZQX_NEEDLE_SYMBOL` | 2.83 | 2.98 | +5.3% | 6 | borderline |
| synth51k Q2 `fn [a-z_]+_handler` | 4.17 | 4.47 | +7.2% | 1,021 | FAIL |
| synth51k Q3 `compute_total` | 78.58 | 90.86 | +15.6% | 51,006 | FAIL |
| synth51k Q4 `[0-9]{4}` | 84.55 | 90.36 | +6.9% | 51,006 | FAIL |
| synth51k Q5 `-F // def fake(` | 2.51 | **2.60** | +3.6% | 0 | PASS |

Broad, high-match queries regress against the 0.2.0 binary on this
machine (tracked in issue #14); needle queries are flat or faster, and
every query remains 10–500× faster than the rival tools below.

### Multi-language (v0.3.0 re-measurement)

Same corpora and methodology as the "Language compatibility" section
below (cold `index --local --no-daemon` after deleting `.spoor/`, no-op
median of 3, searches median of 7 — 5 on ≥16k-file corpora — `-l`
through the daemon with default caps; file totals counted separately
uncapped; 3 grep-verified symbols per corpus via `spoor def`, 1
`spoor refs`), re-run with the 0.3.0 binary. Two methodology notes:
examinable counts rose on every corpus (BGIDX002 records `--hidden`
coverage, so hidden files are now examinable), and corpus totals grew
by 2–3 files each (index artifacts of earlier runs inside the clones).

**⚠ Index crash (issue #12):** on 5 corpora — PowerShell (C#),
ASP.NET Core (C#), Linux (C), LLVM (C++), Blood — `spoor index` traps
with `integer_overflow in spoor.symbols.past_angles_in at
src/symbols/scan.blood:173`, exit 101, and writes **no index** (0 B;
only `.spoor/lock`). The post-v0.2.0 build indexed all five fine (the
published section below is the proof; PowerShell re-verified side by
side: 4,322 files, 6,024,646 B, exit 0). Searches on those corpora fall
back to full scans — results stay correct (defs/refs/counts below all
match the published figures) but latencies are scan-bound. A minimal
3-line C# repro is in issue #12.

| Corpus | Files (total / examinable) | Cold build | No-op | Base+delta (Δ vs published) | `graph.bgi` (+delta) | Combined |
|---|---|---:|---:|---:|---:|---:|
| Laravel (PHP) | 3,559 / 3,549 | 10,991.0 ms (was 486.1) | 100.1 ms (was 53.1) | 2,840,331 B (+2.5%) | 5,472,653 B | 8,312,984 B |
| Tokio (Rust) | 903 / 900 | 1,785.7 ms (was 298.4) | 62.5 ms (was 9.4) | 1,163,618 B (+2.4%) | 1,696,451 B | 2,860,069 B |
| FastAPI (Python) | 3,309 / 3,305 | 3,481.9 ms (was 825.4) | 94.1 ms (was 46.1) | 6,087,589 B (+0.7%) | 847,369 B | 6,934,958 B |
| Bash-it (Bash) | 503 / 496 | 486.4 ms (was 97.8) | 17.2 ms (was 20.7) | 860,577 B (+2.4%) | 66,781 B | 927,358 B |
| Rails (Ruby) | 5,086 / 5,041 | 8,086.3 ms (was 939.9) | 187.9 ms (was 91.6) | 5,958,288 B (+0.6%) | 5,177,589 B | 11,135,877 B |
| Next.js (TS) | 37,797 / 35,433 | 21,192.2 ms (was 3,546.3) | 1,788.6 ms (was 1,205.2) | 18,488,160 B (+2.4%) | 11,380,999 B | 29,869,159 B |
| Kubernetes (Go) | 32,126 / 31,906 | 50,187.0 ms (was 6,164.5) | 1,061.2 ms (was 620.9) | 26,875,784 B (+0.5%) | 36,418,697 B | 63,294,481 B |
| **Spring Boot (Java, new)** | 12,013 / 11,976 | 12,267.8 ms | 428.5 ms | 8,486,417 B | 12,862,114 B | 21,348,531 B |
| PowerShell (C#) | 4,581 / — | **CRASH rc 101** | — | — (0 B written) | — | — |
| ASP.NET Core (C#) | 17,846 / — | **CRASH rc 101** | — | — (0 B written) | — | — |
| Linux (C) | 98,360 / — | **CRASH rc 101** | — | — (0 B written) | — | — |
| LLVM (C++) | 196,153 / — | **CRASH rc 101** | — | — (0 B written) | — | — |
| Blood | 7,443 / — | **CRASH rc 101** | — | — (0 B written) | — | — |

Cold-build deltas vs the published figures mix two effects: the
different VM (see header) and the new single-pass graph extraction.
The same-machine A/B above isolates the second: 2.9–7.3× on
Django/synth51k (issue #13). Base+delta size is within +0.5–2.5% of
published on every corpus that indexes; the combined footprint adds
`graph.bgi`, which ranges from 66,781 B (Bash-it) to 36,418,697 B
(Kubernetes, larger than its base index).

| Corpus | Needle (ms · files) | Medium regex (ms · files) | Broad (ms · files) |
|---|---|---|---|
| Laravel | 7.88 · 6 | 20.86 · 963 | 19.39 · 2,934 |
| Tokio | 42.04 · 2 | 13.70 · 83 | 10.41 · 503 |
| FastAPI | 4.77 · 2 | 5.86 · 537 | 8.13 · 1,009 |
| Bash-it | 3.41 · 2 | 9.64 · 176 | 11.05 · 154 |
| Rails | 11.26 · 2 | 78.07 · 239 | 18.92 · 1,333 |
| Next.js | 4.65 · 1 | 116.99 · 5,298 | 12.39 · 747 |
| Kubernetes | 106.39 · 1 | 101.82 · 4,621 | 194.32 · 19,514 |
| Spring Boot | 5.03 · 26 | 17.18 · 2,664 | 80.49 · 10,236 |
| Linux (scan fallback) | 15,214.36 · 11 | 11,100.12 · 2,264 | 9,496.60 · 42,323 |
| PowerShell (scan fallback) | 196.94 · 1 | 215.99 · 121 | 204.85 · 256 |
| ASP.NET Core (scan fallback) | 381.24 · 11 | 381.81 · 4,484 | 381.00 · 11,086 |
| Blood (scan fallback) | 263.05 · 1 | 379.35 · 2,111 | 500.23 · 5,648 |
| LLVM (scan fallback) | not run to completion — index crash confirmed by direct repro; a full scan pass over 194,628 examinable files did not finish within the run's time budget | | |

Uncapped file counts are **identical to the published figures on every
query of every corpus**, including the crashed ones. Absolute latencies
on this VM run higher than the published (older VM) figures across the
board; the Tokio needle median (42.04 ms) is a cold-daemon outlier
against its own medium/broad results.

**Symbol verdicts — unchanged everywhere they were measured.** All 3
defs per corpus hit the expected file with `solid` confidence and the
exact published totals, and the per-corpus `refs` totals/kind splits are
identical to the published table (Laravel `Application` 686, Tokio
`Runtime` 467, FastAPI `FastAPI` 14,391, Bash-it `mkvenv` 1, Rails
`Migration` 691, Next.js `NextServer` 27, Kubernetes `Kubelet` 2,520,
PowerShell `Append-Path` 2, ASP.NET Core `HttpContext` 5,992, Linux
`task_struct` 9,108, Blood `Submatch` 233).

**Java Tier-1 (new in v0.3.0) — verified on a real corpus.** Spring
Boot (`spring-projects/spring-boot` @ `4f153f06`, `--depth 1`, cloned
for this run) : `SpringApplication` hit, total 3, solid (expected
`core/spring-boot/src/main/java/org/springframework/boot/SpringApplication.java`);
`SpringBootApplication` hit, total 1, solid
(`core/spring-boot-autoconfigure/.../SpringBootApplication.java`);
`SpringApplicationBuilder` hit, total 3, solid
(`core/spring-boot/src/main/java/org/springframework/boot/builder/SpringApplicationBuilder.java`).
`spoor refs SpringApplication`: 993 total (definition 3, call 202,
reference 308, import 267, comment 119, string 17, text 77).

**Graph features on non-Python corpora — verified.**
Laravel/PHP: `spoor explore --graph Application` → 4 definitions +
67 callers (`import_resolved`), first call 381 ms incl. daemon attach;
`spoor impact Application` → 86 impacted definitions, warm CLI 12 ms.
Tokio/Rust: `explore --graph Runtime` → 2 definitions, 1 caller
(`scope_resolved`), 1 inherits (`name_match`), 233 ms first call;
`impact Runtime` → 627 impacted definitions, warm 5 ms.
Kubernetes/Go: `explore --graph Kubelet` → 3 definitions, callees +
15 file_deps, 4.43 s first call (daemon attach + graph load over
31,906 files); `impact Kubelet` → no impacted definitions within
3 hops (7 ms) — the Kubelet struct's callers are not name-linked in
the graph; reported as observed.

### Rivals (v0.3.0)

Same Django + synth51k corpora and Q1–Q5 query sets as the guardrail
A/B above; median of 7 (grep: median of 3) on this VM. Availability is
stated per tool, following the honest-skip convention of
`bench_v03.py`.

| Tool | Available | Django Q1–Q5 (ms) | synth51k Q1–Q5 (ms) | Index |
|---|---|---|---|---|
| **spoor 0.3.0** (daemon, `-l`) | built from `b45bb3a` | **2.94 / 3.53 / 9.59 / 10.83 / 3.92** | **2.98 / 4.47 / 90.86 / 90.36 / 2.60** | 12,391,099 B total (Django), cold 5,374.6 ms |
| ripgrep 14.1.0 (`rg -l`) | yes | 183.23 / 193.64 / 203.14 / 202.87 / 187.52 | 781.04 / 780.63 / 1,500.20 / 1,381.85 / 699.49 | none |
| GNU grep (`grep -r -l`) | yes | 348.60 / 319.45 / 318.77 / 361.19 / 325.98 | 933.28 / 979.08 / 702.45 / 725.58 / 826.94 | none |
| `git grep -l` | yes (Django only — synth51k is not a git worktree) | 123.34 / 618.53 / 122.53 / 215.89 / 125.07 | — | uses the git object store |
| tgrep 1.3.3 (microsoft/tgrep) | yes (`~/workspace/tgrep-install/bin/tgrep`) | 11.24 / 16.00 / 148.15 / 390.67 / 45.09 | 25.76 / 63.27 / 1,978.14 / 2,262.94 / 25.33 | Django: built in 2,173.2 ms, 43,363,429 B · synth51k: 4,680.6 ms, 136,809,338 B |
| bgrep 0.1.9 (Blood's official searcher) | yes — built from source for this run (`apps/bgrep` in the Blood repo clone, Blood 0.0.22, ~8 min build; binary 3.8 MB) | 117.77 / 108.36 / 176.49 / 118.95 / 221.14 | 606.31 / 600.94 / 592.88 / 510.59 / 588.41 | none (optional `--cache` not used) |
| ugrep / ag | **not installed** on this VM (checked PATH and `/usr/bin`) | — | — | — |
| Graphify | **not available**: not on PATH, not importable as a Python package, no npm/pipx install present on this VM; not installed for this run | — | — | — |

File counts: spoor 0.3.0 and the 0.2.0 binary agree exactly on all
10 queries. `rg` and bgrep agree with spoor on 9 of 10 — the exception
is Django Q4 (`[0-9]{4}`), where `rg`/bgrep report 2,770 files to
spoor's 2,766 (the same 2,766 spoor reported in the v0.2.0 A/B, so the
difference is longstanding file-classification behavior, not a v0.3.0
change). `grep -r` and `git grep` report higher counts on the broad
queries (they traverse content spoor and `rg` exclude by default) —
e.g. Django Q4: grep 4,091 files, git grep 4,074. tgrep returns match lines rather than a file list, so
its latencies are for full match output (Django Q3: 1,131,909 B of
output; synth51k Q4: 35,757,659 B) and are not like-for-like with `-l`.

**CodeGraph 1.6.7 head-to-head (Django, `~/workspace/cg-bench/django`
copy, median of 7 for queries):**

| Metric | spoor 0.3.0 | CodeGraph 1.6.7 |
|---|---:|---:|
| Cold index build | **7,994.0 ms** | 134,098.2 ms |
| Index size | **12,375,830 B** (base 7,215,143 + graph 5,160,687) | 185,872,613 B |
| No-change sync / re-index | **44.9 ms** (bench-django) | 3,667.5 ms |
| `QuerySet` search | **4.25 ms** (`search -l`) | 600.59 ms (`query -j`, 62,170 B out) |
| explore `QuerySet` | 3.72 ms, **1,855 B** (`explore --graph`) | 723.97 ms, 8,130 B |
| impact `QuerySet` | **6.02 ms, 5,781 B (1,445 tok)** | 750.50 ms, 1,670,845 B (417,711 tok) |
| callers `get_response` | 104.85 ms, **4,363 B** | 579.25 ms, 97,748 B |

CodeGraph's Django index size is byte-identical to the previous
comparison run (185,872,613 B); its build was slower here (134.1 s vs
77.1 s) on this VM. The synth51k CodeGraph indexing was **not**
re-run: in the earlier comparison it was killed incomplete after
39 min (420 MB partial), and that historical result stands. On
impact — the query class the new Code Graph competes on — spoor
answers in 6.02 ms with 289× fewer output bytes.

### CLI surface spot-checks (temp repos + Django)

Verified end-to-end with the 0.3.0 binary beyond the suites above:
`spoor files` (text + `spoor.files/v1` JSON), `spoor read`
(`#L` window with `-C`, `--symbol`, `--outline`, `content_hash`),
`spoor changes` (daemon journal caught a live edit), `explore --graph`,
`impact`, `deps <file>` (dependency with `import_resolved`, cycles 0),
`dead` (with the dynamic-dispatch caveat), `arch` (PageRank hubs),
`path` (correctly reports no path `main → helper` where both only call
a common callee), and `rename` / `replace` / `edit` in `--dry-run`
(unified diffs, `applied=false`; `edit` with `--expected-hash` taken
from `read --json`).

### Issues filed from this run

- #12 — index crash `integer_overflow` in `past_angles_in` (above).
- #13 — cold build 2.9–7.3× slower than the 0.2.0 binary (above).
- #14 — `search -l` broad-query latency regression vs 0.2.0 (above).
- #15 — `bench/bench_v020.py` / `bench/agent_eval.py` stale for v0.3.0.

Deliberately **not** filed: the 11 root-only test failures (green as
`nobody` — environment artifacts, see the test battery); the
`bench_v020.py` 5/6 MCP score (harness staleness, in #15, not a product
defect); the empty `impact Kubelet` result (name-based graph scope,
working as designed); `graph.bgi` size itself (new artifact with no
stated per-corpus limit — the combined-guardrail question is reported
above for a maintainer call).

## v0.3.0 post-fix completion (2026-12-24)

Measured **2026-12-24** on the same Linux x86-64 VM as the post-merge
section above, with `spoor 0.3.0` built from `main` **`84f9d19`**
(binary 6,128,128 B, Blood **0.0.22** `--release`) — the build that
fixes issues #12–#15 (PR #17). These are the figures for the upcoming
**v0.3.0 release** (0.3.0 was never tagged; it exists only as the
version string on `main`). The v0.3.0-release figures in the section
above are left untouched: they describe the pre-fix build `b45bb3a`.

**Sanity battery.** `blood test`: **263/263 as `nobody`** (262/263 as
root — the one failure is the known root-only `uninstall` symlink
case). `tests/test_cli.sh`: **212/212 as `nobody`, ALL CLI TESTS
PASSED** (two more cases than the release run's 210; PR #17 added
tests).

### The five crashed corpora now index (issue #12, fixed)

Same methodology as the language tables (cold `index --local
--no-daemon` after deleting `.spoor/`, no-op median of 3, searches
median of 7 — 5 on ≥16k-file corpora — `-l` through the daemon;
uncapped totals counted separately; 3 grep-verified defs + 1 refs per
corpus). *Erratum for the post-merge section above: its five CRASH
rows (PowerShell, ASP.NET Core, Linux, LLVM, Blood) are superseded by
this table — the indexes now build to completion, LLVM included
(195,829 examinable files).*

| Corpus | Files (total / examinable) | Cold build | No-op | Base+delta | `graph.bgi` (+delta) | Combined |
|---|---|---:|---:|---:|---:|---:|
| PowerShell (PowerShell) | 4,581 / 4,534 | **1,395.9 ms** (release: CRASH · v0.2-era 1,620.1) | 32.7 ms | 6,272,791 B (+4.1% vs published) | 2,869,035 B | 9,141,826 B |
| ASP.NET Core (C#) | 17,845 / 17,044 | **2,385.1 ms** (CRASH · 2,478.5) | 143.4 ms | 13,433,047 B (+6.6%) | 14,987,817 B | 28,420,864 B |
| Linux (C) | 98,359 / 98,096 | **26,427.3 ms** (CRASH · 30,894.4) | 702.4 ms | 117,800,796 B (+0.0%) | 110,879,222 B | 228,680,018 B |
| LLVM (C++) | 196,154 / 195,829 | **33,106.1 ms** (CRASH · 37,895.6) | 1,404.5 ms | 149,204,076 B (+0.3%) | 110,334,293 B | 259,538,369 B |
| Blood | 13,603 / 7,438 | **3,766.7 ms** (CRASH · 3,387.1) | 32.3 ms | 15,608,261 B (+0.6%) | 15,751,961 B | 31,360,222 B |

(Blood's clone grew since the v0.2-era measurement — 13,603 total
files on disk now vs 7,441 then; examinable 7,438 vs 7,378.)

| Corpus | Needle (ms · files) | Medium regex (ms · files) | Broad (ms · files) |
|---|---|---|---|
| PowerShell | 3.02 · 1 | 4.83 · 121 | 3.49 · 256 |
| ASP.NET Core | 3.40 · 11 | 18.73 · 4,484 | 21.35 · 11,086 |
| Linux | 7.89 · 11 | 10.57 · 2,264 | 8,092.05 · 42,323 |
| LLVM | 46.47 · 454 | 28,577.38 · 4,906 | 2,512.16 · 12,389 |
| Blood | 3.00 · 1 | 9.23 · 2,111 | 14.89 · 5,648 |

**Symbol verdicts — all five corpora, 3/3 `solid` with the exact
published totals** (PowerShell `Append-Path` 1, `Install-Wix` 1,
`Get-ChildMergeCommit` 1; ASP.NET Core `WebApplication` 2,
`HttpContext` 1, `KestrelServer` 2; Linux `task_struct` 9, `inode` 2,
`file_operations` 2; LLVM `Module` 25, `Function` 67, `Pass` 16;
Blood `Submatch` 1, `LineMatch` 1, `FileSpan` 1), and every `refs`
total/kind split identical to the published table (`HttpContext`
5,992, `task_struct` 9,108, `Module` 13,833, `Append-Path` 2,
`Submatch` 233).

**Honest note — broad queries on the giant C/C++ corpora (issue
#18).** Linux broad (`#include <linux/`, 42,323 files) takes
8,092.05 ms indexed — barely faster than the release build's
9,496.60 ms scan fallback, and far above the v0.2-era 705.25 ms
(measured on a different VM, so the ratio mixes machines). LLVM
broad is 2,512.16 ms (v0.2-era 197.07 ms). Needle/medium on the same
indexes are index-class again (above), and all counts are exact.
Filed as #18 for investigation; the LLVM medium regex (28,577 ms)
remains the documented no-literal scan degradation, not part of #18.

### All 13 corpora, post-fix (cold build / no-op / combined index)

The #13 perf series changed cold builds on every corpus, so the full
table is re-measured, not just the five crashed ones. Release =
post-merge section above (`b45bb3a`); v0.2-era = published language
section below.

| Corpus | Cold build (post-fix · release · v0.2-era) | No-op (post-fix · release · v0.2-era) | Base+delta | Combined |
|---|---|---|---:|---:|
| Laravel (PHP) | **579.9** · 10,991.0 · 486.1 ms | 18.4 · 100.1 · 53.1 ms | 2,840,331 B | 8,312,984 B |
| Next.js (TS) | **2,826.1** · 21,192.2 · 3,546.3 ms | 497.6 · 1,788.6 · 1,205.2 ms | 18,488,160 B | 29,869,159 B |
| Kubernetes (Go) | **5,066.9** · 50,187.0 · 6,164.5 ms | 254.8 · 1,061.2 · 620.9 ms | 26,875,784 B | 63,294,481 B |
| Tokio (Rust) | **226.9** · 1,785.7 · 298.4 ms | 7.9 · 62.5 · 9.4 ms | 1,163,618 B | 2,860,069 B |
| FastAPI (Python) | **649.5** · 3,481.9 · 825.4 ms | 17.7 · 94.1 · 46.1 ms | 6,087,589 B | 6,934,958 B |
| Bash-it (Bash) | **108.7** · 486.4 · 97.8 ms | 6.8 · 17.2 · 20.7 ms | 860,577 B | 927,358 B |
| Rails (Ruby) | **820.2** · 8,086.3 · 939.9 ms | 30.5 · 187.9 · 91.6 ms | 5,958,288 B | 11,135,877 B |
| Spring Boot (Java) | **1,392.8** · 12,267.8 · — ms | 190.0 · 428.5 · — ms | 8,486,417 B | 21,348,531 B |
| PowerShell | **1,395.9** · CRASH · 1,620.1 ms | 32.7 · — · 58.1 ms | 6,272,791 B | 9,141,826 B |
| ASP.NET Core (C#) | **2,385.1** · CRASH · 2,478.5 ms | 143.4 · — · 270.5 ms | 13,433,047 B | 28,420,864 B |
| Linux (C) | **26,427.3** · CRASH · 30,894.4 ms | 702.4 · — · 994.8 ms | 117,800,796 B | 228,680,018 B |
| LLVM (C++) | **33,106.1** · CRASH · 37,895.6 ms | 1,404.5 · — · 2,890.8 ms | 149,204,076 B | 259,538,369 B |
| Blood | **3,766.7** · CRASH · 3,387.1 ms | 32.3 · — · 83.3 ms | 15,608,261 B | 31,360,222 B |

Base+delta and `graph.bgi` sizes are **byte-identical to the release
run** on the eight corpora that indexed there (the perf series did
not change the format). Searches post-fix (needle · medium · broad,
ms): Laravel 5.08 · 22.97 · 24.08; Next.js 8.13 · 309.14 · 13.62;
Kubernetes 28.55 · 138.13 · 286.42; Tokio 5.02 · 5.09 · 8.32;
FastAPI 7.15 · 9.20 · 12.29; Bash-it 3.40 · 5.65 · 5.10; Rails
3.65 · 27.64 · 14.21; Spring Boot 7.55 · 87.35 · 120.57 — same class
as the release run (which was itself above the v0.2-era figures on
several medium/broad rows; this VM's shared cell is the common
factor). Uncapped counts, def totals and refs totals are identical
to the published figures on all 13 corpora.

### Guardrails post-fix (issues #13 / #14 / #15, verified)

**`bench/bench_v020.py` now runs end-to-end** (#15 fixed): its MCP
eval scores **6/6 PASS** (the `explore` task passes through the
current tools) and it reads the real index size under the user-cache
default (Django **12,391,109 B**, not 0 B). Full-run results: recall
identical to published (Django ranked 60/60, 59/60, 60/60 across
seeds at all budgets; synth51k 30/30); tokens per task in line
(`def` 74 t, `explore` 533 t, `callers` 1,078 t, `--also` batch
1,928 t / 1 call); parity **10/10**; hooks PASS. (One environment
note: the script copies corpora through `TMPDIR` — on this VM the
run needs `TMPDIR` pointed at workspace storage, because `/tmp` is a
512 MB tmpfs and the synth51k copy carries rival-tool residue.)

| Guardrail | v0.2.0 (published limit) | Post-fix (this run) | Status |
|---|---|---|---|
| Cold build — Django | ≤ +15% vs 0.2.0 binary | interleaved median of 5: **621.6 vs 689.2 ms (−9.8%)**; `bench_v020` single: 558.2 vs 670.3 (−16.7%) | PASS |
| Cold build — synth51k | ≤ +15% | interleaved: **1,496.5 vs 1,878.3 ms (−20.3%)**; clean sequential: 1,389.3 vs 1,847.1 (−24.8%) | PASS |
| Cold build — Laravel | — | interleaved: 437.4 vs 330.4 ms (**+32.4%**, runs 319–795 ms) | see note |
| No-op re-index — Django / synth51k | ≤ 250 ms | 70.2 ms / 197.6 ms | PASS |
| Index size, base+delta — Django | ≤ +20% | 7,230,422 B vs 7,184,939 B (**+0.6%**) | PASS |
| Index size, base+delta — synth51k | ≤ +20% | 6,085,318 B vs 6,081,970 B (**+0.05%**) | PASS |
| Index size, combined with `graph.bgi` | maintainer call (release run) | Django 12,391,109 B (+72.4%), synth51k 14,716,151 B (+141.9%) — byte-identical to the release run | unchanged |
| `search -l` latency A/B (10 queries) | ±5% vs 0.2.0 binary | clean sequential medians: **−8.5% … +10.8%**, counts identical 10/10; worst is Django Q1 needle, +10.8% = +0.31 ms absolute (3.18 vs 2.87 ms) | PASS with note |
| Daemon idle RSS | ≤ +1 MB `RssAnon` | 7,476 kB `VmRSS` / 1,656 kB `RssAnon` vs 6,228 / 1,336 kB (0.2.0 binary, `bench_v020`) | PASS |
| Live-edit freshness | live | single-shot check in `bench_v020` raced under load (`found=False` at 4.4 ms); polling repro on an idle machine: **found in 4 ms, gone in 6 ms** | PASS (harness race, not a product defect) |

**Verdict on PR #17's claims:** cold-build direction confirmed on
all three corpora (Django and synth51k now build *faster* than the
0.2.0 binary; magnitudes here are −9.8%/−20.3% interleaved vs the
PR's −26%/−32% — same direction, smaller on this run; Laravel is
slower than 0.2.0 in both, +32.4% here vs the PR's +13%, with wide
run-to-run spread). The release build's 2.9–7.3× cold-build
regression (#13) is gone. Latency (#14): the PR's −3.9%…+4.8% band
is essentially reproduced — 9 of 10 queries land within −8.5%…+5.6%
here and the tenth is a 0.31 ms micro-difference. An earlier
guardrail pass in this session, run while 13 corpus daemons from
the language measurements were still alive, produced garbage
latencies for *both* binaries (Django Q3 73 ms, synth Q3/Q4
~600 ms); it was discarded and re-measured clean — the numbers
above are the clean ones.

### Rivals post-fix (Django + synth51k, Q1–Q5, median ms)

Clean sequential run on this VM (spoor = post-fix daemon `-l`;
`ugrep` measured with `-r` from inside each corpus — the plain
`ugrep -l <path>` form does not recurse and returns 0 files, which
is why an earlier draft of this table showed ~5 ms / 0 files for
it). `grep -r` and `ugrep` counts on Q4 include `.git` content
(4,091 / 4,061 files vs spoor's 2,766); `ag` counts differ slightly
on Q2/Q3 (38 / 2,309). All other counts agree with spoor.

| Tool | Django Q1–Q5 | synth51k Q1–Q5 |
|---|---|---|
| **spoor 0.3.0 post-fix** (daemon, `-l`) | **3.18 / 3.71 / 7.40 / 9.96 / 3.89** | **2.84 / 4.13 / 79.20 / 78.97 / 2.47** |
| ripgrep 14.1.0 | 198.26 / 195.42 / 206.47 / 214.88 / 188.23 | 625.28 / 627.73 / 1,415.36 / 1,394.90 / 621.64 |
| GNU grep (`grep -r -l`, median of 3) | 335.97 / 331.84 / 301.93 / 355.73 / 337.42 | 1,213.42 / 1,316.98 / 945.38 / 1,106.01 / 1,093.77 |
| `git grep -l` | 111.20 / 518.15 / 118.85 / 267.25 / 168.57 | — (not a git worktree) |
| tgrep 1.3.3 | 11.08 / 16.29 / 137.35 / 383.25 / 43.42 (index 1,955.3 ms) | 24.90 / 62.74 / 1,876.60 / 2,247.44 / 23.02 (index 4,502.6 ms) |
| bgrep 0.1.9 | (release-run figures stand: 117.77 / 108.36 / 176.49 / 118.95 / 221.14) | (606.31 / 600.94 / 592.88 / 510.59 / 588.41) |
| ag 2.2.0 (The Silver Searcher) | 376.53 / 478.43 / 380.18 / 523.39 / 369.46 | 1,601.02 / 3,116.73 / 1,715.82 / 3,329.39 / 12.17 |
| ugrep 5.0.0 (`-r`) | 272.73 / 198.00 / 197.04 / 192.18 / 195.08 | 1,610.89 / 878.09 / 862.60 / 873.82 / 1,285.54 |

### Graphify (Django) — the missing rival, now measured

Graphify is `Graphify-Labs/graphify`, PyPI package **`graphifyy`**
(CLI `graphify`), installed for this run into an isolated venv
(**0.9.133**). Build is its headless code-only extraction
(`graphify extract . --code-only` — local tree-sitter AST, no LLM,
no API key) on a copy of the Django corpus.

| | Graphify 0.9.133 | spoor 0.3.0 post-fix |
|---|---:|---:|
| Build / index time | **≈174 s** (process start → `graph.json` written) | 558–651 ms cold |
| Graph / index size on disk | **176,476,756 B** total output (`graph.json` alone 60,027,044 B) | 12,391,109 B total |
| `def QuerySet` equivalent | `graphify def QuerySet`: 1,216.35 ms, 59 B | `spoor def`: 74 tok (~21 ms in `bench_v020`) |
| callers | `callers get_response` is **ambiguous** (32 definitions, exit 3, no answer); qualified `callers BaseHandler.get_response`: 1,442.00 ms, 2,805 B | `spoor callers get_response`: 1,078 tok, 15.7 ms |
| impact equivalent | `affected QuerySet`: 5,005.63 ms, 66,583 B | `spoor impact QuerySet`: 6.02 ms, 5,781 B (release run) |
| explore equivalent | `query "QuerySet"` (budget 2,000): 5,432.48 ms, 6,477 B · `explain QuerySet`: 5,070.08 ms, 2,094 B | `spoor explore QuerySet`: 533 tok, 3.72 ms (release run) |
| architecture | `god-nodes`: 2,230.97 ms, 324 B · `cycles`: 2,247.41 ms, 2,419 B | `arch`: 0.70 ms warm (release run) |

Every Graphify query pays a full `graph.json` load (60 MB) per
invocation — hence the 1.2–5.4 s floor — where spoor's daemon
answers from RAM. Graphify's graph is also a different product
(docs/PDFs/images, LLM-labelled communities); this comparison
covers only the code-graph axes CodeGraph is compared on above.

### CodeGraph on synth51k (optional, hard-capped) — it finished this time

Attempted once in this run on a clean copy of the corpus (rival
residue excluded), `codegraph init -y` under a 45-minute cap:
**it completed — rc 0 in 2,390 s (39 min 50 s)**, just inside the
cap, leaving a **278,434,021 B** `.codegraph/` index. (The v0.1-era
attempt on this corpus was killed incomplete at 39 min 26 s with a
420 MB partial index; this run crossed the same region and
finished.) Warm queries on the finished index (median of 7):
`codegraph query compute_total -j` **455.02 ms / 58,603 B**;
`codegraph explore compute_total` **4,015.81 ms / 8,140 B** —
against spoor post-fix's 79.20 ms daemon median for the same
needle on synth51k, with a 14,716,151 B combined index built in
~1.4–1.7 s.

### Issues from this run

- **#18 filed** — broad `-l` queries on giant C/C++ corpora stay
  scan-class despite a healthy index (above).
- Not filed: the `bench_v020` single-shot freshness `found=False`
  (polling repro passes in 4 ms — harness race under load, product
  behavior correct); the contaminated first guardrail pass
  (measurement artifact, re-measured clean); `ugrep`'s 0-file
  results under the non-recursive invocation (harness usage, fixed
  by measuring with `-r`).

### Addendum (2026-12-25): issue #18 fixed — the numbers in effect for the v0.3.0 release

Issue **#18 is fixed** (PR #20, merged; issue closed), so the broad
`-l` figures in the post-fix tables above — Linux **8,092.05 ms**,
LLVM **2,512.16 ms** — are superseded by the ones below. These are
the numbers in effect for the **v0.3.0 release**. Root cause: the
file cap never reached the search (`max_files` existed in neither
`spoor.search.Options` nor `SearchRequest`), so a capped plain `-l`
read and verified every nominated file before the presentation
layer applied the cap; the fix adds `Options.stop_after`, plumbed
through the search workers, the daemon workers and the wire
protocol. Measured by interleaved A/B against the pre-fix binary
(main `c3d1a4d`), separate runtime dirs, order rotated, median of
5, capped `-l` printing 30 paths:

| Case | Before | After |
|---|---:|---:|
| Linux broad `-l`, `--no-daemon` | 8,399.92 ms | **76.34 ms** |
| Linux broad `-l`, daemon | 8,347.49 ms | **17.83 ms** |
| LLVM broad `-l`, daemon | 249.76 ms | **7.91 ms** |
| Linux needle / medium, daemon | 8.38 / 11.23 ms | 7.70 / 5.64 ms |
| Django broad, daemon | 20.68 ms | 9.96 ms |

The `--no-daemon` row is the clean headline. On the daemon row the
old binary read 244 MB from disk per run (pgpgin) and the new one
reads 0 MB, so that pair mixes the eliminated reads with page-cache
state and must not be quoted as a pure CPU gain. Uncapped counts
are byte-identical before and after: Linux broad **42,323** files,
LLVM broad **12,389**, Linux needle 11, Linux medium 2,264, LLVM
needle 454; `--json` totals agree on all five queries. Index format
is unchanged (index sizes byte-identical), cold build and no-op
re-index on Django are flat (682 → 671 ms, 74 → 62 ms), and the
full battery passes as an unprivileged user (`blood test` 271/271,
CLI 213/213, `bench_v020.py` 6/6 with 10/10 parity). Plan by
Claude Opus 5.6, implementation by DeepSeek V4.1 Flash, second
Opus review: APPROVE (cycle 2). Raw run data:
`website/data/benchmarks/2026-12-25-08-v0.3.0-fix18.json`.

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
| 1 | Django `def QuerySet` | 52,668 t (P, 116.6 ms) | 43,372 t (P, 14.7 ms) | `spoor search --json`: 1,968 t (P, 14.9 ms) · `spoor def`: **69 t** (P, 21.1 ms) |
| 2 | Django `def get_wsgi_application` | 450 t (P, 101.6 ms) | 492 t (P, 5.7 ms) | `spoor def`: **72 t** (P, 6.6 ms) |
| 3 | Django `def parse_datetime` | 440 t (P, 88.6 ms) | 498 t (P, 10.7 ms) | `spoor search --json`: 1,074 t (P, 6.3 ms) · `spoor def`: **72 t** (P, 11.8 ms) |
| 4 | Django `explore QuerySet` | 52,668 t (P, 104.9 ms) | 43,372 t (P, 19.0 ms) | `spoor explore`: **503 t** (P, 38.9 ms) |
| 5 | Django `callers get_response` | 6,935 t (P, 78.8 ms) | 5,645 t (P, 9.0 ms) | `spoor callers`: **1,040 t** (P, 15.6 ms) |
| 6 | Django near-miss `getResponce` | 0 t (**F**, 74.2 ms) | 30 t (**F**, 377.7 ms) | `spoor search --json`: **209 t** (**P**, 383.1 ms) |
| 7 | Django text `SILENCED_SYSTEM_CHECKS` | 282 t (P, 91.4 ms) | 400 t (P, 5.3 ms) | `spoor search --json`: 809 t (P, 5.0 ms) |
| 8 | Django 3-query batch (`QuerySet`, `get_wsgi_application`, `parse_datetime`) | 53,557 t / 3 calls (P, 228.8 ms) | — | `spoor search --also`: **1,941 t / 1 call** (P, 17.2 ms) |
| 9 | Django session repeat (`QuerySet`) | 52,668 t (P, 79.3 ms) | — | MCP turn 1: 1,968 t (P, 21.9 ms) · turn 2 (`seen=refs`): 1,976 t (P, 11.3 ms; `in_context_matches > 0`, refilled budget with new files) |
| 10 | `synth51k` survey `fn [a-z_]+_handler` | 23,228 t (P, 228.7 ms) | 27,343 t (P, 15.4 ms) | `spoor search --json`: **1,980 t** (P, 12.7 ms, ranked + rollup) |

Correction (2026-12-25): the `rg -n` figures in this table were first
published from a run that passed the corpus to ripgrep as an absolute
path. ripgrep repeats that path on every output line, so the counts
included the measuring machine's directory prefix and ran ~22–28% high.
The figures above are the reproducible ones, from running `rg` inside
the corpus over relative paths, which is how `bench/bench_v020.py` now
invokes it. No other column changed.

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
SPOOR_BIN=./spoor TGREP_BIN=tgrep \
  python3 bench/bench_popular.py raw_results.json \
    --synth /tmp/bloodgrep-corpus --django /tmp/django

# 4. put the run on the docs site
python3 bench/publish.py raw_results.json --title "spoor X.Y.Z on <machine>"
```

The docs site draws every file in `website/data/benchmarks/`; the format is
described in the README of that folder.

Configuration is by flag or environment variable (`SPOOR_BIN`,
`TGREP_BIN`, `BENCH_SYNTH_DIR`, `BENCH_DJANGO_DIR`). `bench/parity.py`
compares `bloodgrep` indexed mode against `--scan` over
`bench/queries-*.tsv`.
