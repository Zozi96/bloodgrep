---
description: "How bloodgrep works: binary mmap trigram index (base.bgi + delta.bgi), nomination and exact verification, the global daemon, freshness, and the token budget."
sidebar_position: 4
---

# How it works

<div className="archFlow">
  <div className="archNode"><h4>Agent / you</h4><p>Claude Code, OpenCode, Codex, Antigravity, Grok Build, Hermes, or a shell.</p></div>
  <div className="archArrow">→</div>
  <div className="archNode"><h4>CLI or MCP server</h4><p>`bloodgrep search`, hooks, or the `search_code` MCP tool. Same engine underneath.</p></div>
  <div className="archArrow">→</div>
  <div className="archNode"><h4>Global daemon</h4><p>Token-authenticated loopback server. LRU content cache, file watcher, idle shutdown.</p></div>
  <div className="archArrow">→</div>
  <div className="archNode"><h4>mmap trigram index</h4><p>`base.bgi` + `delta.bgi` per repo. Candidate files only; matches verified exactly.</p></div>
  <div className="archArrow">→</div>
  <div className="archNode"><h4>Your files</h4><p>Read at index time and at verification. Never modified, never uploaded.</p></div>
</div>

## The index stores facts, never verdicts

A repository index lives in `<repo>/.bloodgrep/` as two binary segments:

- **`base.bgi`**: the immutable base segment. Header (magic `BGIDX001`,
  format version, FNV-1a header hash), file records (path, mtime, size,
  binary flag), a 257-entry first-byte fanout, a trigram directory, and
  postings encoded as dense bitsets or delta-varint lists.
- **`delta.bgi`**: an incremental overlay bound to the base segment's
  header hash, holding new/changed files and tombstones for deleted ones.
  It compacts back into a new base when stale IDs exceed 15% or overlay
  files exceed 2,000.

For a query, bloodgrep extracts the pattern's *required text*: literal runs
of 3+ bytes that must appear in every match. Their trigrams intersect in
the index to **nominate** a small candidate set. Every candidate is then
verified exactly, in parallel (with SIMD fast paths), against current file
content using a linear-time regex engine. Because verification is exact
and the index can only over-include, indexed, daemon, and `--scan` results
are identical; the parity suite proves this on every release.

An index only serves the folder and format version it was built for. A
legacy SQLite `index.db` from bloodgrep 0.1.x, a moved/copied tree, or a
format mismatch makes search fall back to a declared scan until the next
`bloodgrep index` rebuilds it.

## The global daemon

One daemon per user serves all attached repos:

- **Discovery & auth**: the runtime directory (from `BLOODGREP_RUNTIME_DIR`
  or the OS user cache/runtime dir) is `0700`; `daemon.info` is `0600` and
  holds the loopback TCP port (`127.0.0.1`, ephemeral) and a 256-bit random
  token. Every RPC validates the token in constant time.
- **Freshness with 0 ms lag**: each attached repo has a filesystem watcher.
  Every search first drains queued watch events synchronously, so an edit
  made a millisecond ago is already reflected. Directory renames and moves
  trigger a reconcile. Dirty overlays auto-persist to `delta.bgi` after
  2 s or 100 edits, and on detach/shutdown.
- **Shared cache**: a 16-shard LRU cache of file contents (default
  256 MiB, `--cache-mb` / `BLOODGREP_CACHE_MB`) is shared across repos, so
  repeat searches often never touch disk.
- **Lifecycle**: repos idle for 30 minutes detach; the daemon exits after
  15 idle minutes with no repos (`BLOODGREP_REPO_IDLE_S` /
  `BLOODGREP_DAEMON_IDLE_S`). `bloodgrep daemon stop` flushes everything
  before exiting, and shutdown only removes `daemon.info` if it still
  names that daemon's own pid.

## When it scans instead

bloodgrep degrades transparently, and always says so on stderr, when:

- no index exists and the repo is below 2,000 examinable files,
- broadened filters (`--hidden`, `--no-ignore`, `--include-noise`) exceed
  the index scope,
- the pattern has no literal run of 3+ bytes (for example `[0-9]{4}`);
  even these skip the filesystem walk when an index exists: the daemon
  scans live indexed files from its cache, and `--no-daemon` enumerates
  them from the mapped segments.

## The budget

Results are shaped before they reach an agent: per-file match caps, a file
cap, line truncation, and a token budget measured over the rendered output
at 4 bytes per token. Anything omitted is counted in the final line.
