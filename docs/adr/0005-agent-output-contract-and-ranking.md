# 0005: Agent output contract, ranked pages, and rollups

- **Status:** Accepted for §1–§4 (v0.2 Wave 1, implemented). §5 is direction, not decided.
- **Date:** 2026-12-24
- **Extends:** [0002-binary-index-and-global-daemon.md](0002-binary-index-and-global-daemon.md), [0003-agent-integrations.md](0003-agent-integrations.md)
- **Replaces:** the first draft of this ADR (commit `6791993`). See "What changed from the draft".

## Context

spoor cuts its output to a **Budget**, but spent that budget on whatever came first by path: a definition in `src/z/` lost to fifty calls in `src/a/`. What was cut could only be reached by asking again with a larger budget, a broad query showed the first few files and nothing about the rest, and the JSON had no version.

## Decision

One rule comes before the others: ranking decides **what is shown first**. It never decides whether a line matches, never changes a total, and never drops anything without counting it.

### 1. JSON contract `spoor.search/v1`

- `"schema": "spoor.search/v1"` is the first key of every document. The keys that existed before keep their names, types and meaning. Within v1, keys are only added; anything else is `v2`.
- Every match has an `id`, `<path>#L<line>`, with the path as emitted. It names a place, not content. To take it apart, split at the last `#L`.
- Optional keys appear only when they say something: `next`, `rollup`, `repeats`, `earlier_matches`, `uncollected_matches`, `cursor_drift`.
- `shown_matches + omitted_matches + earlier_matches = total_matches` on every page. `truncated` means that something is still left.
- With `files_only`, `matches` is now empty. It used to hold lines that the option promises to leave out.

Ids take about 20% of a 2,000-token JSON page (19% and 21% on two Django queries). Text output does not pay for them: the path and `L<line>` are already there.

### 2. Cursors

A cursor is base64url and opaque. It holds a format number, the fingerprint of the search, how many **Pieces** were served, a hash of those pieces, and the path and extension it is narrowed to. There is no state on the server: the search runs again and skips what was served.

- The fingerprint covers pattern, rules, filters, root, order, mode, `max_per_file` and `max_line_chars`. A cursor used with another search is refused (exit 2, or a tool error) before anything is searched. Budget, `max_files` and output format may change from page to page.
- If the hash of the served pieces no longer agrees, the page is still given and says so. A change *after* the served part is no drift: nothing is repeated or skipped.
- A page that shows nothing, because the budget is too small for one piece, offers no cursor. Otherwise an agent that follows cursors would loop.

### 3. Ranking

**The order depends on the result alone, not on the route.** The daemon, `--no-daemon` and `--scan` give the same bytes, so a cursor made by one works with the others.

- A score is a class times 256, plus smaller terms. Classes: definition 3, code 2, test 1, vendored or generated 0. A definition of the exact name inside a test, and one of a longer name in code (`BadCursor` for `Cursor`), both score half a class above plain code.
- Within a class: rarity (up to 80), prose (−64), recency (up to 4, relative to the newest matched file), path depth and length (up to −32). Ties break on path, then line. All integers.
- **Rarity** compares the **Required Texts** of a query that has several, such as `a|b`. Document frequency is counted in the verified result, against the number of files examined.
- **Definitions** are recognized from the words on one line, without a parser (`src/search/definition.blood`). C-style definitions without a keyword are not recognized.
- For ranking, a search keeps `max(4 × max_per_file, 20)` lines per file, and a later definition replaces a lesser line. Lines past that are counted as `uncollected_matches`; no cursor reaches them, but `max_per_file: 0` does.
- **Rounds:** every file gets its best `max_per_file` lines before any file gets more.
- **Duplicates** are moved, not hidden: within a round, a line that reads the same as one already shown comes after all new ones, and the first says how many there are (`repeats`).
- **Merging:** up to 5 adjacent matching lines of a file and round are one piece, shown or left out together.
- A page is the longest run of pieces that fits the budget and the caps.

**Where it applies:** `--json`, MCP `search_code`, and CLI text on request (`--order ranked`, `--cursor`, `--overview`). Plain CLI text is unchanged. `--order walk` gives pages in path order.

### 4. Rollups

When a first page shows fewer than half of 20 or more matched files, it adds counts by folder, by extension, and for the files with the most matches. `--overview` / `--no-overview` (MCP `overview`) force it on or off.

- Each group has a cursor that opens just that group; paging and rollups work inside it. A summed-up rest, and the files directly in a folder, have none.
- Folders are opened, widest first, while there are at most 8 groups. Folder and extension counts always add up to the whole.
- A rollup takes at most half of the budget. It shrinks to 4 groups of a kind, then goes, before the matches do.

### Modules

New: `spoor.contract` -> `query`, `files`; `spoor.rank` -> `search`, `contract`. Changed: `budget` -> `rank`, `contract`, `search`, `query`; `cli` and `mcp` also -> `rank`, `contract`. Still acyclic.

The daemon's search reply now carries ranking signals, so its opcode is new (7). A client and daemon that disagree get "unknown op", and the client searches by itself.

## What changed from the draft

| Draft | Now | Why |
|---|---|---|
| Rarity from trigram `doc_freq` in the **Index** | Counted in the verified result | The index has no numbers on a scan, so routes would rank differently, breaking the parity tests and cursors. The trigram numbers are also overestimates. |
| Cursor stamp from the index header and delta time | Hash of the served pieces | Flushing the delta would report drift where nothing changed; edits still in daemon memory would be missed. |
| CLI text is reordered | Unchanged | Existing text output must stay as it is. |
| Identical lines fold into one, listing 3 places | Moved back, all still reachable | A rename needs every place. |
| Ids end in a match ordinal, `.0` | Path and line | Only the first match in a line is known, so it would always be 0. |
| `expand` command and `expand_hit` tool | Deferred | An existing test fixes the MCP tool list, and the id can already be read with any file tool. |
| Tier × 64 | Class × 256 | Rarity alone could outweigh a tier. |
| `--explain`, `--ext`, `mode`, budget in the cursor | Dropped | Nothing needs them yet, and v1 keys are permanent. |

## Consequences

- **Recall:** `bench/recall.py` takes names defined once and used in 10 or more files, and asks whether the definition is on the first page. On Django, 3 samples of 60 names: ranked 98–100% at 500, 1,000 and 2,000 tokens; walk order 21–30%, 33–36% and 53–58%. The first sample was used for tuning, the other two were not. This covers definition lookup in Python only, not usage surveys or other languages.
- **Cost:** medians on the 51k-file corpus, JSON through the daemon, before and after: 4 → 4 ms, 4 → 8 ms and 16 → 27 ms for three selective queries. When all 51,006 files match: 157 → about 415–450 ms. The draft's target of 5% is not met. The time goes to a `stat` per matched file, more lines per file, and sorting.
- Ranking is a guess and can be wrong. `--order walk` is the way out, and totals never depend on it.

## 5. Later waves (not decided)

- **Zero results:** say what was skipped, and suggest verified near misses.
- **Batch queries** with one shared budget, **working set** from the daemon's watch events, and **cost per response**. New keys are additive in v1.
- **Expanding an id** to the lines around it.
- **Session memory:** cursors and ids do not depend on a session, so it can be added without `v2`.
