# 0001: Modular single-package layout under `src/`

- **Status:** Accepted
- **Date:** 2026-12-23

## Context

All 8 source files (~2.8k LOC) lived flat at the repository root alongside documentation, scripts, and build artifacts:

- `index.blood` had grown to 1,043 LOC mixing the public `Index` interface, freshness/diffing, SQLite persistence, filesystem security checks/locking, and inline tests, while its private helper `trigrams.blood` sat loose beside it at the root.
- Upward dependencies pointed back into `main.blood`: `index.blood` called `bloodgrep.now_ms`/`wall_ms`, `mcp.blood` shared `namespace bloodgrep` and called `version()`/`println()`, and the indexed-vs-scan parity test in `index.blood` depended on `bloodgrep.search` and `bloodgrep.query`.
- Unit tests were inline inside production files instead of sibling `*_tests.blood` files.

## Decision

Keep `bloodgrep` as a single Blood package with `src: "src"` in `package.blood`, organized into one directory per module with a 1:1 mapping between directory and `namespace`:

- `src/main.blood` (`bloodgrep`): thin composition root dispatching CLI subcommands, `mcp`, and `mcp-worker`, passing `VERSION` down.
- `src/cli/` (`bloodgrep.cli`): CLI parsing, subcommand handlers, human-readable output, and exit codes.
- `src/mcp/` (`bloodgrep.mcp`): stdio JSON-RPC server (`server.blood`) and supervised worker process (`worker.blood`).
- `src/budget/` (`bloodgrep.budget`): pure rendering and token-budget shaping (`present`, `one_line`).
- `src/search/` (`bloodgrep.search`): search planning, file reading, line matching, and clipping.
- `src/index/` (`bloodgrep.index`): single public 4-function interface (`nominate`, `refresh`, `describe`, `drop`) backed by five internal files: `index.blood` (facade & faults), `freshness.blood` (rows, diffs, gathering), `sqlite.blood` (schema, snapshots, queries, writes), `disk.blood` (symlink/hardlink guards, `-shm`/`-wal` checks, locks), and `trigrams.blood` (trigram extraction, delta-varint packing, sorted-set ops).
- `src/query/` (`bloodgrep.query`): pure pattern compilation, matching, and required-text extraction.
- `src/files/` (`bloodgrep.files`): directory walking, noise rules, and binary detection.

Move inline tests into sibling `*_tests.blood` files, and move the indexed-vs-scan parity test from `index` to `src/search/search_tests.blood`.

Keep the dependency graph strictly acyclic:

- `main` -> `cli`, `mcp`
- `cli` -> `budget`, `search`, `query`, `index`, `files`
- `mcp` -> `budget`, `search`, `query`
- `budget` -> `search`
- `search` -> `query`, `index`, `files`
- `index` -> `files`

## Alternatives Considered

### Multi-package `workspace.blood`

Splitting into `workspace.blood` with separate `package.blood` manifests per module (`pkg/query`, `pkg/index`, etc.) was rejected for now:

- At ~2.8k LOC it adds manifest, `caps`, and `grants` boilerplate without new safety guarantees, since Blood already enforces effect purity per function via `needs { ... }` (`query` and `budget` already need no capabilities).
- Revisit a workspace split if the search engine needs to be published as a reusable library, or to confine `walk`'s `allow_ffi: true` strictly to a `files` package. The 1:1 folder-to-namespace layout and acyclic DAG make that future promotion mechanical.

## Consequences

- `Index` keeps the same 4-function public interface while isolating the filesystem trust boundary in `src/index/disk.blood`.
- Zero upward dependencies into `main.blood` and zero test-time cycles between `search` and `index`.
- `*_tests.blood` files are excluded from binary builds and targeted automatically by `blood test <file>`.
- `build.sh`, `tests/test_cli.sh`, `tests/mcp_client.py`, and `bench/` require no changes.
