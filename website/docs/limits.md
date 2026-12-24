---
sidebar_position: 2
description: "bloodgrep's current limits, stated upfront: Blood pre-alpha pin, no context lines or glob filters, regex caps, platform coverage."
---

# Status and current limits

Read this before adopting. These limits are also stated in the repo
README, upfront, on purpose.

- **Blood 0.0.21 is pre-alpha.** bloodgrep is written 100% in
  [Blood](https://github.com/anomalyco/blood), a young pre-alpha language
  whose compiler and standard library evolve rapidly. bloodgrep pins
  Blood **0.0.21** strictly; newer Blood releases may break source builds
  until updated. Use the prebuilt binary installer if you do not plan to
  build from source.
- **Platform and CI coverage.** Prebuilt binaries and CI cover Linux
  x86-64 / arm64 and macOS arm64. There is no Intel macOS release.
  Windows uses portable Blood APIs but has no prebuilt binary and is
  untested in CI.
- **Line-based text search, not AST and not a full `rg` replacement.**
  No `--symbols` annotations yet, no context lines (`-A`/`-B`/`-C`), no
  glob/type filters (`-g`/`--glob`, `-t`/`--type`), no multiline (`-U`),
  and no PCRE lookaround/backreferences. The regex cap is 4,096 bytes and
  the `-F` literal cap is 1 MiB. Agent hooks pass unsupported
  `grep`/`rg` commands through untouched.
- **Index, freshness, and cache boundaries.** Unindexed repos below
  2,000 examinable files scan directly; once indexed, the index is
  always used. Freshness relies on mtime + size, so an edit that
  preserves both needs `bloodgrep index --rebuild`. Broadened filters
  (`--hidden`, `--no-ignore`, `--include-noise`) and queries without
  required text degrade explicitly on stderr. The daemon's LRU cache
  skips individual files larger than 4 MiB.
- **Fast-moving agent schemas.** External coding-agent hook and plugin
  formats change quickly; run `bloodgrep doctor` anytime to verify
  installed integrations.
