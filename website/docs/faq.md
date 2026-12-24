---
sidebar_position: 9
description: "bloodgrep FAQ: ripgrep scope, stale indexes, the daemon, platforms, the Blood pre-alpha pin, and full removal."
---

# FAQ

### Is bloodgrep a ripgrep replacement?

For agent-driven search in indexed or large repositories, that is the
point. It is not a full `rg` replacement: no context lines
(`-A`/`-B`/`-C`), no glob/type filters, no multiline, no PCRE
lookaround. See [Status and limits](./limits.md). For one-off searches
in small unindexed directories it deliberately steps aside and scans
(or lets your existing tools work: the hook only redirects when an
index exists or the repo has 2,000+ files).

### Can a stale index hide a match?
No. The index only nominates candidates from stored facts (paths, mtimes,
sizes, trigrams); every reported match is verified against current file
content, and in daemon mode watch events drain before every query. The
one honest exception class is an edit that preserves both mtime and size;
`bloodgrep index --rebuild` covers it.

### What happens to my v0.1.x index?
The SQLite `index.db` format was replaced in 0.2.0 by `base.bgi` +
`delta.bgi`. The old file is detected, search falls back to a declared
scan, and the next `bloodgrep index` rebuilds in the new format.

### Is the daemon safe to leave running?
It binds only `127.0.0.1` on an ephemeral port, requires a 256-bit token
on every RPC (stored in a `0600` file inside a `0700` runtime directory),
detaches repos after 30 idle minutes, and exits after 15 idle minutes
with nothing attached. `bloodgrep daemon stop` flushes all pending
changes before exiting.

### Which platforms are supported?
Prebuilt binaries: macOS arm64, Linux x86-64, Linux arm64. Windows uses
the same portable Blood APIs but has no prebuilt binary yet and is
untested in CI.

### Blood is pre-alpha. Does that make bloodgrep risky?
bloodgrep pins Blood 0.0.21 exactly, ships as a single prebuilt binary
(nothing to compile for end users), and its entire behavior is covered by
unit, CLI, MCP, installer, integration, and parity suites that run on
three OS targets for every release.

### How do I remove everything bloodgrep installed?
`bloodgrep setup --remove` undoes agent integrations;
`bloodgrep uninstall` additionally stops the daemon and removes the
binary. `bloodgrep drop <repo>` removes one repo's index.
