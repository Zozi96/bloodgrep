# 0004: Rename bloodgrep to spoor

- **Status:** Accepted
- **Date:** 2026-12-24
- **Release:** v0.1.0 (versioning restarts for the new name; the
  bloodgrep-era releases and tags were removed from the renamed repo
  so its release history starts clean with spoor)

## Context

The Blood language itself ships an official ripgrep-style searcher named
**bgrep** (`apps/bgrep` in anomalyco/blood, distributed via Homebrew as
`anomalyco/tap/bgrep`). "bloodgrep" reads as bgrep's full name and was
constantly at risk of being mistaken for the official tool. The two
tools are also different in kind — bgrep is a scan-first `rg` replacement
for humans; this tool is index-first and built for coding agents — so
the grep-style name described the product badly.

## Decision

Rename everything to **spoor** (the track or scent an animal leaves;
the tool follows the trail through a codebase):

- Repository: `Zozi96/bloodgrep` → `Zozi96/spoor` (GitHub redirects the
  old URL).
- Binary/CLI: `bloodgrep` → `spoor`; Blood package name and namespaces
  `bloodgrep.*` → `spoor.*`.
- Index directory: `<repo>/.bloodgrep/` → `<repo>/.spoor/`.
- Environment variables: `BLOODGREP_*` → `SPOOR_*` (no aliases kept;
  this is a breaking release).
- MCP server name, plugin/skill names and paths, hooks, templates and
  the six agent integrations all use the new name.
- Docs site: `zozi96.github.io/bloodgrep/` → `zozi96.github.io/spoor/`.
- Brand assets regenerated for the new name (paw-print mark, same dark
  background and brand red `#dc1f3a`).

Historical documents (ADR 0001–0003, `BENCHMARKS.md`, `REPORT.md`) keep
the old name on purpose: they record what was decided and measured at
the time.

## Migration

- **Index directories:** the index format did not change. On first use,
  if a repo has `.bloodgrep/` and no `.spoor/`, spoor renames the
  directory in place (`spoor.index.migrate_legacy_dir`, called from
  index obstacle checks and parent-index discovery) and uses the
  migrated index as-is. The walker and the daemon watcher also keep
  skipping `.bloodgrep/` as noise so an unmigrated directory is never
  indexed as content.
- **Daemon runtime dir / state dir:** not migrated. The old daemon
  keeps its own runtime directory and exits on its idle timeout (or via
  `bloodgrep daemon stop` before upgrading); spoor's daemon uses the
  new `spoor` runtime directory. Integration state recorded by
  `bloodgrep setup` under the old state dir is not carried over: run
  `spoor setup` once after upgrading and it re-records everything under
  the new name.
- **Installed integrations:** entries written into agent config files by
  `bloodgrep setup` still point at the old binary name. Run
  `spoor setup` after upgrading; `spoor doctor` verifies the result.

## Consequences

Breaking change, released as spoor v0.1.0 (the version restarts with
the name): scripts calling `bloodgrep`, the
`BLOODGREP_*` variables, or paths under `.bloodgrep/` must be updated
(the index directory migrates itself; the rest does not). GitHub
redirects keep old repository and release URLs working.
