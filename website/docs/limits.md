---
sidebar_position: 2
description: "spoor's current limits, stated upfront: Blood pre-alpha pin, platform coverage, no AST or PCRE, regex caps, and when the index cannot help."
---

# Status and current limits

Read this before adopting. These limits are also stated in the repo
README, upfront, on purpose.

- **Blood 0.0.23 is pre-alpha.** spoor is written 100% in
  [Blood](https://github.com/anomalyco/blood), a young pre-alpha language
  whose compiler and standard library evolve rapidly. spoor pins
  Blood **0.0.23** strictly; newer Blood releases may break source builds
  until updated. Use the prebuilt binary installer if you do not plan to
  build from source.
- **Platform and CI coverage.** Prebuilt binaries and CI cover Linux
  x86-64 / arm64 and macOS arm64. There is no Intel macOS release.
  Windows uses portable Blood APIs but has no prebuilt binary and is not
  covered by CI: it builds and most of it works, but some tests still fail.
- **Lexical, not AST, and not a full `rg` replacement.** Definitions and
  the code graph are read from the text, without a parser or LSP, and
  every graph edge states its confidence. In searches there is no
  replacement output (`--replace`), inverted matches (`-v`) or PCRE
  lookaround/backreferences. The regex cap is 4,096 bytes and the `-F`
  literal cap is 1 MiB. Agent hooks pass `grep`/`rg` commands without
  an equivalent through untouched.
- **Index, freshness, and cache boundaries.** Without an index, every
  search scans; agent hooks stay inactive in unindexed repos below 500
  examinable files. Once indexed, the index is used at any size.
  Freshness relies on mtime + size, so an edit that preserves both
  needs `spoor index --rebuild`. The index covers hidden files, but
  `--no-ignore`, `--include-noise` and queries without required text
  fall back to a scan and say so on stderr. The daemon's LRU cache
  skips individual files larger than 4 MiB.
- **Fast-moving agent schemas.** External coding-agent hook and plugin
  formats change quickly; run `spoor doctor` anytime to verify
  installed integrations.
