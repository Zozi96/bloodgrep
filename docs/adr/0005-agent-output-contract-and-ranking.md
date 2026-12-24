# 0005: Agent output contract, ranked pages, and rollups

- **Status:** Accepted for §1–§4 (v0.2 Wave 1) and §5 (Wave 2), implemented. §6 is a constraint on later work. §7 is direction, not decided.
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
- Optional keys appear only when they say something: `next`, `rollup`, `repeats`, `earlier_matches`, `uncollected_matches`, `cursor_drift`, and since Wave 2 `diagnostics` and `suggestions` (§5).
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

The daemon's search reply now carries ranking signals, so its opcode is new (7; see §5 for 8). A client and daemon that disagree get "unknown op", and the client searches by itself.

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

## 5. Empty results (v0.2 Wave 2)

A search that finds nothing is explained, in `diagnostics` and `suggestions` in JSON and as notes in text. Both keys are additive, so the schema stays `v1`. One rule comes before the others: **every number was counted, and every suggestion was looked up, for that search.** What was not found out is left out, and `partial` says so.

- **Skipped files** come from the walk itself: the tree is walked with and without the ignore rules, and the difference is what they leave out. There is no second reading of `.gitignore` that could disagree. A file can count for several reasons, so that each number is true by itself. `.git` and `.spoor` are not counted.
- **Binary and unreadable files** are counted by the search as it passes them over, or by the index, which knows the binary ones. The daemon's replies carry both, so its opcode is new again (8).
- **The index** is `current` or `stale` after comparing it with the disk (`--no-daemon`), and `live` with the daemon. If the daemon knows fewer files than are on disk, that is `stale` too. A scan says `none` or `unused`: it reads every file, so the index cannot be the reason.
- **Near misses** start from the whole names in the pattern of 4 letters or more; `get\w+` has none. Names in the searched files are compared: the same up to case, the same words joined otherwise, or similar. Similar means at least half of all trigrams shared, or one typing mistake in 5 letters or more; names with different digits never are. The trigrams of the index only decide which files are read first (at most 2,000). A scan reads them all.
- Each of at most 5 suggestions is then searched for with the same rules, filters and route, put in its place in the pattern if that matches, else by itself. A name that is in the files as typed gets no suggestions, and similar names are left out when there is another spelling.
- **Few results:** with 1 or 2 matches, a pattern that is a single name gets its usual other spellings, looked up in at most 200 ms. There are no diagnostics, and nothing is read to find similar names.
- **Limits:** 2 seconds, and in MCP at most half of what is left of the time limit. A pattern that needs the PikeVM is never tried with a suggestion in it. In a short token budget, suggestions go first, then diagnostics; no match gives way to them.

New module: `spoor.explain` -> `search`, `daemon`, `index`, `files`, `query`. Changed: `budget`, `cli` and `mcp` also -> `explain`. Still acyclic.

**Cost**, only for searches that find nothing; medians: Django (7,000 files) about 250–300 ms with the index and 0.5–0.8 s on a scan, from under 10 and about 95 ms. 51,000 files: 0.15–0.3 s with the daemon, 0.3–1 s with `--no-daemon`, 2.1 s on a scan.

## 6. Addendum: room for symbols (v0.3, design note only)

v0.3 plans symbol queries (`find_symbol`, approximate callers, `explore`) that work at query time, on top of the daemon's `nominate_only`: the index names files, and the symbols are read from them as they are now. Nothing of that is built here. The contract must not stand in its way, so:

- **An id names a place, not a kind of result.** A symbol result points to its lines with the same `<path>#L<line>`, and an id from `search_code` can be the input of a symbol query. What a symbol adds, such as its name, kind, end line or confidence, goes in new keys. The form of the id does not change.
- **A cursor belongs to a list of pieces, not to text matches.** Its fingerprint covers whatever decides that list. A symbol query uses its own fingerprint, with the kind of query in it, so that cursors of one are refused by the other. A piece can be a symbol or a caller; offset, stamp and narrowing keep their meaning.
- **The output layer takes results, it does not make them.** `budget` and `contract` must not assume that a piece came from a regex match, or that there is one query per response. A different kind of document gets its own `schema` name, not a `v2` of this one.
- **Approximate means marked.** Callers found by name are guesses. They say so in the result, and totals never mix them with verified matches.
- **`nominate_only` stays a nomination.** It returns files to read, never symbols.

## 7. Later waves (not decided)

- **Batch queries** with one shared budget, **working set** from the daemon's watch events, and **cost per response**. New keys are additive in v1.
- **Expanding an id** to the lines around it.
- **Session memory:** cursors and ids do not depend on a session, so it can be added without `v2`.
