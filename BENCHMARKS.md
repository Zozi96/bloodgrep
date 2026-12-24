# Benchmarks: bloodgrep vs the popular search tools

Measured 2026-12-23 on the development VM (Linux x86-64, shared CPU,
1.5 cores — absolute values carry run-to-run noise; medians within one
run are comparable). bloodgrep is compared against ripgrep, GNU grep,
git grep, ag, ugrep and tgrep — the tools people actually reach for.

> **Version measured:** the binary benchmarked here is bloodgrep
> **0.1.0**, built from `main` @ `eccf141`. The 0.1.2 release only
> changes CLI validation and documentation (argument errors, `--help`,
> exit codes); it does not touch the search engine, the index or the
> output path, so these numbers describe the current release's engine.

## Methodology

- Median of **7 runs** with 1 warmup run first, warm cache, `-l` mode
  (file names only) for pure search speed.
- Parity: the set of files with a match per tool plus the total count
  of matching lines (bloodgrep JSON vs `rg -c` / `grep -rc` /
  `git grep -c`).
- Extra run with **full output** (bloodgrep JSON vs rg text) on Q1 and
  Q2 of each corpus, median of 5.
- bloodgrep is measured in two modes: **indexed** (`--index`) and
  **scan** (`--scan`). tgrep is measured in two modes: **disk**
  (on-disk index, no server) and **serve** (resident server, its
  optimal mode).

## Versions

| Tool | Version |
|---|---|
| bloodgrep | 0.1.0 (built from `main` @ eccf141, Blood 0.0.19) |
| ripgrep (rg) | 14.1.0 |
| GNU grep | 3.11 |
| git grep | git 2.43.0 |
| ag (the silver searcher) | 2.2.0 |
| ugrep | 5.0.0 |
| tgrep (microsoft/tgrep) | 1.3.3 |

## Corpora

| Corpus | Files | Size | Description |
|---|---|---|---|
| synthetic-51k | 51,008 | ~210 MB on disk with indexes | Generated corpus (51,006 code files + fixtures); see `bench/gen_corpus.py` |
| django-real | 7,109 | ~60 MB | A real clone of the Django repository |

## Results — synthetic-51k corpus (ms, median of 7, `-l` mode)

| Query | bloodgrep-index | bloodgrep-scan | rg | grep -r | git grep | ag * | ugrep * | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|---|
| Q1 needle `ZQX_NEEDLE_SYMBOL` (6 files) | **639** | 1,867 | 1,011 | 1,374 | 1,192 | 1,980 | 1,805 | 77 | **5** |
| Q2 medium regex `fn [a-z_]+_handler` (1,021 files) | **431** | 1,726 | 1,203 | 1,368 | 1,385 | 3,162 | 1,103 | 104 | **13** |
| Q3 ubiquitous `compute_total` (51,006 files) | 2,002 | 1,902 | 1,676 | **778** | 997 | 1,718 | 929 | 3,478 | 1,019 |
| Q4 no literal `[0-9]{4}` (51,006 files) | 1,489 | 1,470 | 2,202 | **1,302** | 1,489 | 2,616 | 1,120 | 3,798 | 1,531 |
| Q5 fixed `// def fake(` (0 files) | **390** | 1,847 | 1,021 | 1,671 | 1,178 | 2,588 | 2,077 | 31 | **11** |

\* ag/ugrep on the synthetic corpus come from a supplementary pass
(`bench/bench_ag_ugrep_synth.py`, same methodology): they vanished
from `/usr/bin` mid-run when the VM service restarted and were
reinstalled afterwards. On Django they were measured in the main run.

## Results — real Django corpus (ms, median of 7, `-l` mode)

| Query | bloodgrep-index | bloodgrep-scan | rg | grep -r | git grep | ag | ugrep | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|---|
| Q1 needle `class QuerySet` (4 files) | 589 | 1,508 | 404 | 528 | **377** | 1,030 | 615 | 10 | **8** |
| Q2 medium regex `def [a-z_]+_handler` (37 files) | **204** | 550 | 294 | 387 | 905 | 610 | 394 | 16 | **8** |
| Q3 broad `from django` (2,300 files) | 324 | 589 | 308 | 267 | **177** | 468 | 275 | 126 | **30** |
| Q4 no literal `[0-9]{4}` (2,766 files) | 337 | 340 | **216** | 205 | 264 | 564 | 217 | 371 | **62** |
| Q5 common fixed `def get` (468 files) | **166** | 325 | 287 | 224 | 310 | 494 | 268 | 40 | **13** |

## Indexes: build, incremental and size

| Metric | bloodgrep synthetic | tgrep synthetic | bloodgrep Django | tgrep Django |
|---|---|---|---|---|
| Cold build | 24,609 ms | **10,129 ms** | 10,754 ms | **2,747 ms** |
| Re-index, no changes | **802 ms** (incremental) | 6,175 ms | **93 ms** (incremental) | 5,314 ms |
| Incremental, 10 files touched | 1,453 ms | n/d (its reindex is the row above) | 582 ms | n/d |
| Index size | **22.5 MB** | 136.8 MB | **13.1 MB** | 43.4 MB |

Notes: bloodgrep's cold build varied a lot between the day's runs
(9.5 s / 18.3 s / 24.6 s on the synthetic corpus) because of the VM's
shared CPU; the table shows this run's value. bloodgrep's index is
**6.1× smaller** than tgrep's on the synthetic corpus and **3.3×** on
Django, and its no-change incremental re-index is ~8–57× cheaper than
reindexing tgrep; tgrep builds its cold index 2.4–3.9× faster.

## Payback point of the bloodgrep index

Saving per selective query against rg (rg − bloodgrep-index) divided
by the cold build cost:

| Corpus | Query | Saving/query vs rg | Pays back in |
|---|---|---|---|
| synthetic-51k | Q1 needle | 372 ms | **~66 searches** |
| synthetic-51k | Q2 medium regex | 772 ms | **~32 searches** |
| synthetic-51k | Q5 fixed | 631 ms | **~39 searches** |
| Django | Q1 needle | −185 ms (loses) | never on this query |
| Django | Q2 medium regex | 89 ms | **~121 searches** |
| Django | Q5 common fixed | 121 ms | **~89 searches** |

**Against tgrep the index never pays back on these corpora:**
tgrep-disk already answers selective queries in 10–104 ms (vs
166–639 ms for bloodgrep-index) and tgrep-serve in 5–62 ms, and its
cold build is faster too. bloodgrep's advantage over tgrep is not
per-query speed: it is index size (3–6× smaller), cheap incremental
re-indexing, and not needing a resident server.

## Full output (median of 5; bloodgrep JSON vs rg text)

| Corpus / Query | bloodgrep JSON | rg text |
|---|---|---|
| synthetic Q1 | **382 ms** / 1,290 B | 833 ms / 618 B |
| synthetic Q2 | **399 ms** / 164,681 B | 892 ms / 101,079 B |
| Django Q1 | **113 ms** / 1,147 B | 188 ms / 718 B |
| Django Q2 | **114 ms** / 9,778 B | 198 ms / 8,633 B |

With full output, indexed bloodgrep was faster than rg in all 4
cells, but its JSON output weighs 1.1–2.1× rg's text (it is the
format designed for agents, not the most compact one).

## Result parity

### synthetic-51k: total parity
In all 5 queries, **every** tool (including ag/ugrep from the
supplementary pass and tgrep in both modes) returned exactly the same
set of files, and the matching-line totals agree: Q1 = 6,
Q2 = 1,021, Q3 = 102,012, Q4 = 327,039, Q5 = 0.
- Q5 deserves a note: the literal `// def fake(` **does not exist**
  in the corpus; all 9 tools return 0 files (parity on empty; the
  times measure a search with no result).

### Django: parity with three divergences, all scope, not engine
Where the scope coincides, the result sets coincide. The differences:

1. **Q4 `[0-9]{4}` — bloodgrep finds 4 fewer files than rg/ag/tgrep**
   (2,766 vs 2,770; 24,141 vs 24,149 lines): they are
   `jquery.min.js`, `select2.min.css`, `select2.full.min.js` and
   `xregexp.min.js`. Verified by hand: bloodgrep excludes them via
   its **default noise filter** (`*.min.*`); with `--include-noise`
   the match in `jquery.min.js` is found. rg/ag/tgrep do not exclude
   minified files by default.
2. **Q4 — grep -r and git grep find 1,308 more files** (4,074): they
   include hidden files (`.github/workflows/*`,
   `.git-blame-ignore-revs`) and binaries (locale `.mo` files) that
   bloodgrep/rg skip by default. ugrep finds 1,295 more for the same
   reason (it searches binaries by default). Line totals: grep
   26,852 / git grep 26,694 vs bloodgrep's 24,141.
3. **Q3 `from django`** — grep/git grep +1 file
   (`.github/workflows/postgis.yml`, hidden directory) and ag +9
   (files under `docs/` that its ignore handling includes); line
   totals 9,487 vs 9,488. **Q2** — ag +1 file
   (`tests/requests_tests/tests.py`, same scope/ignore cause).

Measurement artifact not to confuse with divergence: `grep -rc` also
prints the files with 0 matches, so its file set in count mode
includes the whole corpus (51,007 / 7,109); its **line totals** are
comparable and agree except for the scope divergences explained
above.

## Incidents during the run

- The first full run died mid-way in a **service restart** that
  killed the process; it was relaunched detached (`setsid`) with
  partial saves after each query. Some cells of that aborted run
  (ag/ugrep Q1–Q3 on synthetic) were consistent with the later
  supplementary pass.
- ag/ugrep vanished from `/usr/bin` in that restart (the VM's
  ephemeral root) and were reinstalled during the run: on the
  synthetic corpus they were measured in a separate supplementary
  pass; on Django, inside the main run.

## Honest conclusions

1. **tgrep-serve wins everything, by a lot** (5–62 ms on selective
   queries): it is a resident server with the index in memory; it is
   bloodgrep's direct competitor and today it is in another league
   of per-query latency. Even **tgrep-disk** (no server) beats
   bloodgrep-index on every selective query in both corpora
   (10–104 ms vs 166–639 ms): bloodgrep pays its freshness sweep
   (walk+stat) and runtime startup on every invocation.
2. **bloodgrep-index does beat rg on selective queries over the
   large corpus** (639 vs 1,011 ms needle; 431 vs 1,203 medium
   regex; 390 vs 1,021 fixed), and ties or wins on full output. On
   ubiquitous or literal-less patterns the point is lost: Q3 is won
   by grep -r (778 ms) and Q4 is a technical tie with grep/git
   grep/rg depending on the cell.
3. **On the medium repo (Django, 7k files) the advantage almost
   disappears:** rg and git grep win the needle (377–404 vs 589 ms)
   and bloodgrep only wins Q2/Q5 narrowly. The index pays back only
   after ~90–120 selective searches; on the 51k corpus, after
   ~32–66.
4. **bloodgrep-scan is the slowest mode in the field** in almost
   everything (up to 4,695 ms on synthetic Q3 in the aborted run;
   1,470–1,902 ms in the official one): with no index, the engine
   written in Blood does not compete with the Rust/C engines of
   rg/ugrep/grep.
5. **Where bloodgrep clearly wins: index footprint.** 22.5 MB vs
   tgrep's 136.8 MB on 51k files, incremental re-index of 0.09–0.8 s
   with no changes (vs tgrep's 5.3–6.2 s) and no resident process.
   Its defensible niche is small index + cheap incremental + output
   with a token budget for agents, not raw per-query speed.
6. **Correctness:** no bloodgrep result was wrong where the scope
   coincides; the only "lost" matches (Q4 Django) are its default
   noise filter over `*.min.*`, disableable with `--include-noise` —
   worth knowing it is on when comparing against rg.

## Reproducing

The scripts live in [`bench/`](bench/) and need Python 3, a built
`./bloodgrep`, and whichever rival tools you want to measure
(missing tools are skipped and noted in the raw output):

```sh
# 1. generate the synthetic corpus (51,006 files)
python3 bench/gen_corpus.py /tmp/bloodgrep-corpus

# 2. a real medium repo, e.g. Django
git clone --depth 1 https://github.com/django/django /tmp/django

# 3. run the benchmark (median of 7, warm cache, -l mode)
BLOODGREP_BIN=./bloodgrep TGREP_BIN=tgrep \
  python3 bench/bench_popular.py raw_results.json \
    --synth /tmp/bloodgrep-corpus --django /tmp/django

# supplementary pass for ag/ugrep on the synthetic corpus, if needed
python3 bench/bench_ag_ugrep_synth.py raw_ag_ugrep_synth.json \
    --root /tmp/bloodgrep-corpus
```

Configuration is by flag or environment variable (`BLOODGREP_BIN`,
`TGREP_BIN`, `BENCH_SYNTH_DIR`, `BENCH_DJANGO_DIR`); no path is
specific to the machine where these numbers were measured. The
indexed-vs-scan parity battery is `bench/parity.py` (it compares
bloodgrep's two modes against each other over the query files in
`bench/queries-*.tsv`).

These numbers supersede the benchmark table that earlier versions of
the README carried, and the v0.1 internal report in
[REPORT.md](REPORT.md), whose measurements are kept as history.
