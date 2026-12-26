---
description: "How spoor works: binary mmap trigram index (base.bgi + delta.bgi), code graph, nomination and exact verification, the global daemon, freshness, and the token budget."
sidebar_position: 5
---

# How it works

<ol className="archFlow">
  <li className="archStep">
    <span className="archBadge" aria-hidden="true">01</span>
    <div className="archStepBody">
      <div className="archStepTitle">Agent / you</div>
      <p>Claude Code, OpenCode, Codex, Antigravity, Grok Build, Hermes, or a shell.</p>
    </div>
  </li>
  <li className="archStep">
    <span className="archBadge" aria-hidden="true">02</span>
    <div className="archStepBody">
      <div className="archStepTitle">CLI or MCP server</div>
      <p><code>spoor search</code>, hooks, or the <code>search_code</code> MCP tool. Same engine underneath.</p>
    </div>
  </li>
  <li className="archStep">
    <span className="archBadge" aria-hidden="true">03</span>
    <div className="archStepBody">
      <div className="archStepTitle">Global daemon</div>
      <p>Token-authenticated loopback server. LRU content cache, file watcher, idle shutdown.</p>
    </div>
  </li>
  <li className="archStep">
    <span className="archBadge" aria-hidden="true">04</span>
    <div className="archStepBody">
      <div className="archStepTitle">mmap trigram index</div>
      <p><code>base.bgi</code> + <code>delta.bgi</code> per repo, with the code graph beside them. Candidate files only; matches verified exactly.</p>
    </div>
  </li>
  <li className="archStep">
    <span className="archBadge" aria-hidden="true">05</span>
    <div className="archStepBody">
      <div className="archStepTitle">Your files</div>
      <p>Read at index time and at verification. Never uploaded, and changed only by an edit you ask for.</p>
    </div>
  </li>
</ol>

## The index stores facts, never verdicts

A repository index lives in your user cache (`~/.cache/spoor/indexes/<hash>/`
on Linux, `~/Library/Caches/spoor/indexes/<hash>/` on macOS), so the
repository stays clean. `spoor index --local` puts it in `<repo>/.spoor/`
instead. It has two binary segments for search:

- **`base.bgi`**: the immutable base segment. Header (magic `BGIDX002`,
  format version, FNV-1a header hash), file records (path, mtime, size,
  binary flag), a 257-entry first-byte fanout, a trigram directory, and
  postings encoded as dense bitsets or delta-varint lists.
- **`delta.bgi`**: an incremental overlay bound to the base segment's
  header hash, holding new/changed files and tombstones for deleted ones.
  It compacts back into a new base when stale IDs exceed 15% or overlay
  files exceed 2,000.

The same pass writes the **code graph**, `graph.bgi` and its overlay
`graph_delta.bgi`: definitions, imports and calls, read from the text without
a model, a parser or an LSP. Each edge says how sure it is:
`import_resolved`, `scope_resolved` or `name_match`.

<MechanismFigure
  name="trigrams"
  caption="A query is cut into three-byte pieces, and each one is looked up in the index."
/>

For a query, spoor extracts the pattern's *required text*: literal runs
of 3+ bytes that must appear in every match. Their trigrams intersect in
the index to **nominate** a small candidate set. Every candidate is then
verified exactly, in parallel (with SIMD fast paths), against current file
content using a linear-time regex engine. Because verification is exact
and the index can only over-include, indexed, daemon, and `--scan` results
are identical; the parity suite proves this on every release.

<NominationFigure />

An index only serves the folder and format version it was built for. With an
index from spoor 0.2 or older, or in a tree that was moved or copied, search
falls back to a declared scan until the next `spoor index` rebuilds it.

## The global daemon

One daemon per user serves all attached repos:

<MechanismFigure
  name="daemon"
  caption="Events from every repo flow in; each search drains them before it answers."
/>

- **Discovery & auth**: the runtime directory (from `SPOOR_RUNTIME_DIR`
  or the OS user cache/runtime dir) is `0700`; `daemon.info` is `0600` and
  holds the loopback TCP port (`127.0.0.1`, ephemeral) and a 256-bit random
  token. Every RPC validates the token in constant time.
- **Live freshness**: each attached repo has a filesystem watcher.
  Every search first drains queued watch events synchronously without
  waiting: on Linux (`inotify`) an edit is visible on the next query,
  while on macOS (`FSEvents`) the OS can deliver events shortly after
  the write. Directory renames and moves trigger a reconcile. Dirty
  overlays auto-persist to `delta.bgi` after 2 s or 100 edits, and on
  detach/shutdown.
- **Shared cache**: a 16-shard LRU cache of file contents (default
  256 MiB, `--cache-mb` / `SPOOR_CACHE_MB`) is shared across repos, so
  repeat searches often never touch disk.
- **Lifecycle**: repos idle for 30 minutes detach; the daemon exits after
  15 idle minutes with no repos (`SPOOR_REPO_IDLE_S` /
  `SPOOR_DAEMON_IDLE_S`). `spoor daemon stop` flushes everything
  before exiting, and shutdown only removes `daemon.info` if it still
  names that daemon's own pid.

## When it scans instead

spoor degrades transparently, and always says so on stderr, when:

- the repo has no index, whatever its size,
- broadened filters (`--no-ignore`, `--include-noise`) exceed the index
  scope; `--hidden` does not, since the index covers hidden files,
- the pattern has no literal run of 3+ bytes (for example `[0-9]{4}`);
  even these skip the filesystem walk when an index exists: the daemon
  scans live indexed files from its cache, and `--no-daemon` enumerates
  them from the mapped segments.

## The budget

Results are shaped before they reach an agent: per-file match caps, a file
cap, line truncation, and a token budget measured over the rendered output
at 4 bytes per token. Anything omitted is counted in the final line.

<MechanismFigure
  name="budget"
  caption="Lines print until the budget is spent. The rest is counted, not sent."
/>

## Built in Blood

spoor is written 100% in [Blood](https://github.com/anomalyco/blood)
(pinned `0.0.23`), with zero custom C or Rust source files. Value structs,
compile-time derives, typed effects (`needs` / `provide`), and pinned Blood
packages (`regex`, `walk`, `watch`) keep the binary small and explicit.

```blood
namespace spoor.index

priv const BASE_MAGIC: [u8] = b"BGIDX002"
priv const FORMAT_VERSION: u32 = 2u32

@derive(Copy)
pub struct PostingRef {
    pub doc_freq: u32,
    pub is_bitset: bool,
    pub off: u64,
    pub byte_len: u64,
}
```

Every command in `src/main.blood` declares `needs { std.sys.Host }` and
wires live OS services (`std.os.Libc`, `daemon.SockTimeoutSys`,
`std.tasks.PoolTasks`) with `provide`, matching Blood's explicit capability
model.
