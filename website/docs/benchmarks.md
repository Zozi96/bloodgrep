---
description: "bloodgrep benchmarks vs ripgrep, grep, git grep, and tgrep on a 51k synthetic corpus and Django: daemon, disk index, and scan timings, index size, parity."
sidebar_position: 8
---

# Benchmarks

Measured 2026-12-24 on Linux x86-64, median of 7 runs with 1 warmup,
warm cache, `-l` mode. The measured binary was built from the exact code
released as v0.2.0 (it still reported version 0.1.2 at measurement time;
the version bump was the only later change), with Blood 0.0.21, against
ripgrep 14.1.0, GNU grep 3.11, git 2.56.1, and tgrep 1.3.3. Full
methodology, historical SQLite-era numbers, and parity detail live in
[BENCHMARKS.md](https://github.com/Zozi96/bloodgrep/blob/main/BENCHMARKS.md)
in the repo.

<figure className="benchCard">
  <figcaption className="benchLegend">
    <span>51k corpus search time (ms, log scale, shorter is better)</span>
    <span className="benchLegendKeys">
      <span className="benchLegendItem"><i className="benchSwatch" aria-hidden="true"></i>bg-daemon</span>
      <span className="benchLegendItem"><i className="benchSwatch tgrep" aria-hidden="true"></i>tgrep-serve</span>
    </span>
  </figcaption>
  <div className="benchBars">
    <div className="benchGroup">
      <div className="benchRow"><span className="benchLabel">Q1 · daemon</span><div className="benchTrack"><i style={{width: '20%'}}></i></div><span className="benchValue">4.6 ms</span></div>
      <div className="benchRow tgrep"><span className="benchLabel">Q1 · tgrep</span><div className="benchTrack"><i style={{width: '26%'}}></i></div><span className="benchValue">6.8 ms</span></div>
    </div>
    <div className="benchGroup">
      <div className="benchRow"><span className="benchLabel">Q2 · daemon</span><div className="benchTrack"><i style={{width: '25%'}}></i></div><span className="benchValue">6.3 ms</span></div>
      <div className="benchRow tgrep"><span className="benchLabel">Q2 · tgrep</span><div className="benchTrack"><i style={{width: '49%'}}></i></div><span className="benchValue">39.7 ms</span></div>
    </div>
    <div className="benchGroup">
      <div className="benchRow"><span className="benchLabel">Q3 · daemon</span><div className="benchTrack"><i style={{width: '64%'}}></i></div><span className="benchValue">118.1 ms</span></div>
      <div className="benchRow tgrep"><span className="benchLabel">Q3 · tgrep</span><div className="benchTrack"><i style={{width: '100%'}}></i></div><span className="benchValue">1,752.4 ms</span></div>
    </div>
    <div className="benchGroup">
      <div className="benchRow"><span className="benchLabel">Q4 · daemon</span><div className="benchTrack"><i style={{width: '63%'}}></i></div><span className="benchValue">115.0 ms</span></div>
      <div className="benchRow tgrep"><span className="benchLabel">Q4 · tgrep</span><div className="benchTrack"><i style={{width: '100%'}}></i></div><span className="benchValue">1,755.7 ms</span></div>
    </div>
    <div className="benchGroup">
      <div className="benchRow"><span className="benchLabel">Q5 · daemon</span><div className="benchTrack"><i style={{width: '18%'}}></i></div><span className="benchValue">3.9 ms</span></div>
      <div className="benchRow tgrep"><span className="benchLabel">Q5 · tgrep</span><div className="benchTrack"><i style={{width: '33%'}}></i></div><span className="benchValue">12.0 ms</span></div>
    </div>
  </div>
</figure>

## Corpora

| Corpus | Files | Size |
|---|---|---|
| synthetic-51k | 51,008 (51,006 searchable) | 168 MB |
| Django (real clone) | 7,109 (5,670 examinable) | 110 MB |

## Synthetic-51k (ms, median)

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|
| Q1 needle `ZQX_NEEDLE_SYMBOL` (6 files) | 4.6 | **4.1** | 436.3 | 313.9 | 1,473.6 | 43.6 | 6.8 |
| Q2 regex `fn [a-z_]+_handler` (1,021 files) | **6.3** | 12.9 | 390.3 | 272.7 | 1,546.4 | 80.4 | 39.7 |
| Q3 ubiquitous `compute_total` (51,006 files) | **118.1** | 322.8 | 418.0 | 809.8 | 1,324.8 | 1,900.9 | 1,752.4 |
| Q4 no literal `[0-9]{4}` (51,006 files) | **115.0** | 316.7 | 441.6 | 760.7 | 1,389.9 | 2,117.3 | 1,755.7 |
| Q5 fixed `// def fake(` (0 files) | 3.9 | **3.0** | 400.1 | 324.1 | 1,477.6 | 44.9 | 12.0 |

## Django (ms, median)

| Query | bg-daemon | bg-disk | bg-scan | rg | grep -r | git grep | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|
| Q1 needle `class QuerySet` (4 files) | **4.6** | 7.0 | 194.8 | 94.4 | 393.8 | 70.4 | 16.2 | 7.7 |
| Q2 regex `def [a-z_]+_handler` (37 files) | **5.9** | 8.6 | 188.8 | 87.1 | 424.0 | 299.7 | 23.1 | 10.0 |
| Q3 broad `from django` (2,300 files) | **10.7** | 27.5 | 206.3 | 117.3 | 391.0 | 80.3 | 177.4 | 72.5 |
| Q4 no literal `[0-9]{4}` (2,766 files) | **14.3** | 48.5 | 199.6 | 124.9 | 389.5 | 205.4 | 646.9 | 98.1 |
| Q5 fixed `def get` (468 files) | **6.1** | 11.9 | 198.0 | 124.2 | 436.5 | 71.5 | 61.9 | 21.1 |

## Index build and size

| Metric | bloodgrep synthetic | tgrep synthetic | bloodgrep Django | tgrep Django |
|---|---|---|---|---|
| Cold build | **935 ms** | 5,964 ms | **401 ms** | 2,131 ms |
| Re-index, no changes | **205 ms** | 7,020 ms | **92 ms** | 2,185 ms |
| Incremental, 10 files touched | **293 ms** | n/d | **273 ms** | n/d |
| Index size | **6.1 MB** | 133.9 MB | **7.2 MB** | 43.0 MB |

The index is 22.0× smaller than tgrep's on the 51k corpus and 6.0×
smaller on Django; cold builds are 6.4× and 5.3× faster; a no-change
re-index is 34.2× and 23.8× faster.

## Speedups vs tgrep

| Corpus / Query | bg-daemon vs tgrep-serve | bg-disk vs tgrep-disk |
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

## Full output (median of 5; bloodgrep JSON via daemon vs `rg` text)

| Corpus / Query | bloodgrep JSON | rg text |
|---|---|---|
| synthetic Q1 | **4.2 ms** / 1,171 B | 222.0 ms / 516 B |
| synthetic Q2 | **8.8 ms** / 147,307 B | 208.8 ms / 83,722 B |
| Django Q1 | **5.2 ms** / 1,032 B | 70.3 ms / 557 B |
| Django Q2 | **6.3 ms** / 8,904 B | 69.8 ms / 6,954 B |

## Parity

Three-way parity (daemon == `--no-daemon` == `--scan`) matched exactly on
every check in the parity battery (11 checks across both corpora,
including the `defpat` pattern that appears only there): same examined
files, match counts, and matched lines. Cross-tool file counts agree
with ripgrep/tgrep on every query except documented scope differences
(for example the default noise filter excludes `*.min.*` files;
`--include-noise` closes that gap).

About the full-output sizes: the comparison above runs bloodgrep with an
unlimited budget to measure raw engine speed, so its structured JSON
(metadata per file and match) can be larger than ripgrep's plain text.
In agent use the default 2,000-token budget caps what bloodgrep returns;
that cap is the product feature, and this table deliberately disables
it.
