# 0009: Proof and adoption roadmap for v0.4

- **Status:** Accepted
- **Date:** 2026-12-26
- **Extends:** [0006-v03-architecture-and-roadmap.md](0006-v03-architecture-and-roadmap.md), [0007-hooks-that-do-not-decide.md](0007-hooks-that-do-not-decide.md), [0008-safety-net-roadmap.md](0008-safety-net-roadmap.md)

> **Reopened / superseded prior decisions**
>
> - _Replaces the dropped post-gate v0.4–v0.6 roadmap in [ADR-0008](0008-safety-net-roadmap.md)._ The "before the gate" fixes shipped in v0.3.2 stand; the single-repo safety net (§2–§4), end-of-turn hold (v0.5), and linked repositories (§5, [#29](https://github.com/Zozi96/spoor/issues/29)) remain dropped.
> - _Keeps [ADR-0007](0007-hooks-that-do-not-decide.md) §1_ (hooks never decide) and _[ADR-0008](0008-safety-net-roadmap.md) §6_ (no AST, no language server, no embeddings).

## Context

Three empirical studies under [ADR-0008](0008-safety-net-roadmap.md) ruled out the "leftover safety net" premise and clarified where spoor actually creates value:

1. **Single-repo leftover gate ([#26](https://github.com/Zozi96/spoor/issues/26), 60 tasks):** Claude Code without spoor left `0/60` (`0%–6%`) `code` leftovers and `1/60` (`1.7%`, `0%–9%`) breaking leftovers (`code`, `string`, or `config`). Its real baseline is `rg`/grep, not a language server alone.
2. **Cross-repo gate ([#29](https://github.com/Zozi96/spoor/issues/29), 20 tasks → 17 real dependencies):** `stock-aware` (3 lines in `CLAUDE.md` naming `../<sibling>`) missed `1/17` (`5.9%`) genuine downstream files, versus `15/17` (`88%`) for `stock-hint` without the audit rule. Phase 1 (`bench/linked_check.py`) also showed that ADR-0008 §5's self-definition filter dropped `5/5` polyglot mirrored types (`0/39` files kept) and `5/6` wire/CLI probes had no upstream **Definition**.
3. **Paired `compare20` run and `stream-json` traces (`spoor 0.3.2` vs `stock`):** short renames in medium repositories leave `rg` and `spoor` nearly tied once verification overhead is accounted for. Trace inspection found three fixable issues — addressed in `0d796dc`:
   - `initialize.instructions`, `RULE_MD`, and `skills/spoor/SKILL.md` pushed agents to pass `no_ignore` / `include_noise` preemptively (forcing full **Scans**).
   - Always-loaded Claude Code overhead was `13,243 B` (`~3,310 tok`), now slimmed to `7,727 B` (`~1,931 tok`, `−41.7%`).
   - Project-scoped `permissions.allow` is ignored in untrusted/headless Claude Code workspaces, and `bench/leftovers.py` needed per-run `TMPDIR` isolation.

Because short single-repo renames do not show spoor's structural advantage, v0.4 shifts from speculative safety-net features to **proof where the engine matters** and **adoption across platforms and rivals**.

## Decision

### 1. Track A — Prove agent savings on large repositories

Build and run `bench/explore_eval.py` ([#38](https://github.com/Zozi96/spoor/issues/38), [#40](https://github.com/Zozi96/spoor/issues/40)) over **15–20 real tasks** on pinned large open-source repositories (`2,000–15,000+` files across Python, Go, TypeScript, and Rust), focused on work where the **Index**, **Code Graph**, **Budget**, **Surgical Read**, and **Session** memory replace dozens of `Grep` + `Read` calls:

- architecture entry-point and comprehension questions,
- call-path tracing (`caller -> callee`),
- blast-radius / impact analysis for shared **Definitions**,
- multi-file debugging questions.

Methodology rules:

- **Deterministic, non-LLM grading** against verified ground truth checked into the manifest.
- **Same-day paired runs** (`--arm stock spoor`) with identical model, effort, and isolated `TMPDIR`, saving full `usage` tokens, USD cost, turns, wall time, and permission denials for **both** arms.
- **Pre-registered target:** match or beat `stock` on accuracy and cut median cost or turns by **≥ 15%**. If missed, inspect `stream-json` traces and fix root bottlenecks before adding features.
- **Honest publication:** publish raw JSON and summary findings in `BENCHMARKS.md` and `website/data/benchmarks/` regardless of outcome.

### 2. Track B.1 — Windows beta on Blood 0.0.23

Restore Windows x64 CI from commit `6c530ae` and close the remaining gaps from the 2026-12-25 trial ([#39](https://github.com/Zozi96/spoor/issues/39)):

- **29 of 272 unit tests failing:** `uninstall` (12), `cli` (5), `hook` (4), `index` (3), `search` (2), `daemon` (1), `explain` (1), `files` (1).
- **4 suites failing:** `tests/mcp_client.py`, `tests/test_session.py`, `tests/test_integrations.py`, `tests/test_cli.sh`.

Verify `tests/test_dangling.py` and `tests/test_wave1_v030.py`–`test_wave4_v030.py` (explicitly documenting any genuinely POSIX-only skips), add `windows-x86_64` beta archive packaging to `.github/workflows/release.yml`, and add PowerShell install notes to docs. Keep the target labeled **beta** while Blood's Windows x64 build remains experimental.

### 3. Track B.2 — Head-to-head rival comparisons

Measure spoor reproducibly against the four comparisons deferred from ADR-0008 ([#41](https://github.com/Zozi96/spoor/issues/41)):

- **Claude Code with its language server plugin (LSP)**
- **Serena**
- **`codebase-memory-mcp`**
- **Semble**

Cover index build time and disk footprint, warm query latency, always-loaded schema and output tokens, and agent-loop cost/turns/accuracy on a shared subset of `bench/explore_eval.py` (`#38`). Publish full methodology and raw results in `BENCHMARKS.md`, refresh `website/data/benchmarks/`, and regenerate README charts via `docs/assets/generate.py` (with rival versions pinned in methodology and no spoor version numbers in docs prose or chart labels).

### 4. What stays out

- No AST parser, embedded language server, or embeddings (unless a Track A / rival benchmark proves search-by-meaning or name-only matching is losing tasks).
- No end-of-turn blocking/hold hook (`ADR-0007` §1 stands).
- No linked-repository `spoor link` feature or single-repo safety-net expansion (`#27`, `#28`, `#29` stay closed).
- No new MCP tools beyond the existing 7 polymorphic tools (`search_code`, `find_files`, `read_code`, `graph`, `workspace_changes`, `edit_code`, `index_manage`).

## Roadmap

### v0.4: prove it and widen reach

Tracked in [#37](https://github.com/Zozi96/spoor/issues/37).

1. **Track A1:** Build `bench/explore_eval.py` with 15–20 pinned large-repo tasks and deterministic grader ([#38](https://github.com/Zozi96/spoor/issues/38)).
2. **Track A2:** Run same-day `stock` vs `spoor` evaluation and publish results ([#40](https://github.com/Zozi96/spoor/issues/40), blocked by `#38`).
3. **Track B1:** Windows beta on Blood 0.0.23 — fix failing unit/E2E suites, re-enable CI, package beta archive ([#39](https://github.com/Zozi96/spoor/issues/39)).
4. **Track B2:** Head-to-head comparisons against Claude Code + LSP, Serena, `codebase-memory-mcp`, and Semble ([#41](https://github.com/Zozi96/spoor/issues/41), blocked by `#38`).

**Done when:**

- Track A's same-day `stock` vs `spoor` benchmark is published with raw JSON, cost, tokens, turns, wall time, and accuracy (meeting ≥ 15% median cost or turn savings at ≥ parity accuracy, or recording the root-cause fix plan if not).
- Windows x64 CI is green (POSIX-only skips documented) and releases include a smoke-tested `windows-x86_64` beta archive with install instructions.
- All four rival comparisons are published in `BENCHMARKS.md`, `website/data/benchmarks/`, and the README charts.

## Consequences

- Every claim about token, cost, or latency savings rests on same-day agent-in-the-loop measurements with `usage` recorded for both arms, not synthetic microbenchmarks alone.
- Fixing Windows widens spoor's addressable users without compromising Linux or macOS behavior, while keeping Blood's experimental Windows status honest.
- The MCP surface stays lean (`7,727 B` / `~1,931 tok` always loaded after `0d796dc`), and any further tool changes must justify their token tax.

## Open questions

- Should Track A also include a clean `TMPDIR`-isolated `compare20` re-run after `0d796dc` to quantify the footprint trim on short edits separately from large-repo exploration?
- Which adoption signal should guide v0.5 (stars, release downloads, external issues/PRs) while keeping spoor strictly zero-telemetry?
