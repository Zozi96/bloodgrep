---
description: "Every published spoor benchmark: search, indexing, real projects in many languages, code graph and agent tasks, against ripgrep, grep, git grep, ag, ugrep, tgrep, bgrep, CodeGraph and Graphify."
sidebar_position: 8
---

# Benchmarks

Pick a run, a corpus and a rival. The race opens on the fastest rival in the
newest release you can install. Below it is every published result, including
the ones spoor loses.

<BenchmarkRace />

## Search speed

<BenchmarkResults topic="search" />

## Index build and size

<BenchmarkResults topic="index" />

## Languages and real projects

spoor alone, on the biggest open source project of each language.

<BenchmarkResults topic="languages" />

## Code graph and symbols

<BenchmarkResults topic="graph" />

## Agent tasks and tokens

<BenchmarkResults topic="agents" />

## From version to version

<BenchmarkResults topic="versions" />

## How to read this

- **Absolute times do not compare across runs.** They come from different
  machines. Compare tools inside one table.
- **Every spoor mode returns the same matches.** With the daemon, without it
  and with no index, results were identical in every parity check.
- **File counts match ripgrep's, with known exceptions.** By default spoor
  skips noise such as `*.min.*` files; `--include-noise` brings them back.
- **spoor's own columns are red**, and the best value of each comparison is
  bold.

The method, the versions and the discussion of each run are in
[BENCHMARKS.md](https://github.com/Zozi96/spoor/blob/main/BENCHMARKS.md).
To publish a new run, see the
[data format](https://github.com/Zozi96/spoor/blob/main/website/data/benchmarks/README.md).
