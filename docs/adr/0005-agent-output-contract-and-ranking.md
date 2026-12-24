# 0005: Agent output contract, ranked pages, and rollups

- **Status:** Accepted for §1–§4 (v0.2 Wave 1), §5 (Wave 2), §8–§10 (Wave 3), §11 (session memory), §12–§14 (N2–N4 query-time symbols, refs, explore), §15 (C7 sidecar declined for v0.2.0), and §16 (C6 gated hooks and session link), implemented. §6 is a constraint on later work. §7 is direction, not decided.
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
- Optional keys appear only when they say something: `next`, `rollup`, `repeats`, `earlier_matches`, `uncollected_matches`, `cursor_drift`, since Wave 2 `diagnostics` and `suggestions` (§5), and with session memory `session`, `in_context` and `changed_since_sent` (§11).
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

- **Batch queries**, the **working set** and the **cost per response** are done: §8, §9 and §10.
- **Expanding an id** to the lines around it.
- **Session memory** is done: §11. It needed no `v2`, as cursors and ids do not depend on a session.

## 8. Batches (v0.2 Wave 3)

Several searches in one call: `--also PATTERN`, repeatable, on the CLI, and the array `also` in `search_code`. At most 10 in all. On the CLI they share every option. In MCP each item of `also` can have its own `path`, `fixed`, `ignore_case` and `word`; the rest comes from the call.

- **Each query is the search it would be alone.** It has its own ranking, counts, explanation and `next`, and that cursor is used without `also`. A call with both a cursor and `also` is refused.
- **One budget.** Fixed parts (headings, what each query cost, the stamp) are set aside first. The rest is divided so that no query gets more than it needs, and none less than an equal part unless it needs less. That is repeated up to 4 times, as it only shows on a page what a query needs. What a page leaves of its share goes to the pages after it.
- **A line is paid for once.** If an earlier query of the batch shows the same line, a later one only refers to it: `shown_elsewhere` (`line` and `query`) in JSON, `(shown for query N)` in text. It counts as shown. Clipped lines are always sent, as they can be clipped in different places.
- **One deadline.** Every query first gets an equal part of the time that is left. Those that did not finish are tried again with what the others left over, if that is more than they had. Explanations come last and get at most half of the time that is left. MCP uses 80% of its limit, because the process is killed at the limit itself. The CLI has `--timeout`, by default as long as the MCP limit; `0` is none.
- **An error belongs to its query.** A refused pattern, a missing path or a query that ran out of time has `error` in its place, and the others are answered. Under a deadline a pattern that needs the PikeVM is refused, as nothing can stop it within a line. MCP reports `isError` only when every query failed. The CLI exits with 0 if anything matched, else 2 if a query failed, else 1.
- **JSON:** `schema`, then `queries`, an array of result objects with `query` (its number, from 1) and `pattern` in place of `schema`, then `truncated` for the whole. `roots` and `filters` are said once when they are the same for all, otherwise by each query.

New modules: `spoor.ask` -> `search`, `daemon`, `index`, `query` (one search by the best route), and `spoor.batch` -> `ask`, `budget`, `explain`, `rank`, `contract`. The page itself is in `src/budget/shared.blood`.

## 9. Working set and freshness (v0.2 Wave 3)

- **The journal** (`src/daemon/journal.blood`) holds, for each repo that the daemon has attached, which files were added or changed and when the daemon saw it. Deleted files are not in it. It is in memory only and holds at most 10,000 paths. When there are more, the older half is forgotten.
- **It says how far it can be trusted.** `began_ms` is when the first entry can be from. From `since_ms` on, every change is in it. Forgetting entries moves `since_ms` forward. When the index is replaced, the journal is set aside and goes on when the repo is attached again, also with a later `since_ms`, because nobody watched in between. What a reconciliation finds when a repo is attached is not entered.
- **Windows.** `--modified-since` (MCP `modified_since`) takes an age or a UTC time and goes by modification time, so it works on every route. `--changed-this-session` (`changed_this_session`) also takes files that the journal has, because a file that was moved into place can be new and yet have an old time.
- **When the session began** is when the MCP server started or, on the CLI, when the daemon began to watch the repo. On the CLI it needs the daemon and is refused without it (exit 2). MCP then goes by modification time and says so.
- **A window hides nothing in silence.** `window` in JSON, or a note, counts the files and matches left out. `session.complete` is false when the journal does not reach back to the start of the session.
- **`--order recent`** ranks as before among files of about the same age, and puts newer files first. Age is relative to the newest matched file and doubles from one minute, so the order does not depend on the clock.
- **`freshness`** is in every JSON document: the state of the `index` as in §5 and, if it was used, `age_s` since it last changed and its `generation`. The generation is another one after every file that is added, changed or removed, and is the same on disk, in memory and in `spoor status`.
- The window and the order are part of the cursor's fingerprint, the window as it was typed: `2h` remains the same search on the next page.

The search reply of the daemon carries the time each file changed and the state of the journal, so its opcode is new again (9).

## 10. Cost of a response (v0.2 Wave 3)

`usage` is the last key of a JSON document: `tokens`, counted as the budget counts them and including the stamp itself and the notes next to the page; `search_ms`; `explain_ms` if there was something to explain; and `ruled_out_files`, how many of `examined_files` the index ruled out so that nobody read them. In a batch it is there for the whole, and for each query without `tokens`.

- **Every number was measured for that response.** There are no estimates of what was saved.
- **The room for the stamp is fixed** (200 bytes), so that the same search is always cut at the same place, whatever the numbers are.
- **Text:** in MCP the stamp is a line `stats: ...`, or a note after a list of paths or when the budget is under 1,000 bytes. On the CLI it goes to stderr: with `--stats` for plain text, always for pages. Plain text on stdout has not changed.

## 11. Session memory (v0.2, C2)

An agent asks similar things again and again, and pays each time for lines that it already has. The daemon now remembers which lines it was sent. Lines that are proven unchanged are not sent again, and their part of the budget goes to new ones.

**The rule:** calling a changed line unchanged is a wrong answer; sending a line twice only costs tokens. So whatever is not proven is sent.

### Whose context

A **Session** is one context that reads results. What matters is whether the text is still in front of the reader, so an identity that is merely likely is no use.

| Caller | Session | Holds |
|---|---|---|
| MCP | Each `spoor mcp` process gives itself a random name. `SPOOR_SESSION` from the host replaces it, and the argument `session` replaces it for one call | One server process per conversation, which is how hosts use stdio. **Subagents that share the server are not told apart**, unless each passes its own `session` |
| CLI | None of its own. `--session NAME`, or `--seen` with `SPOOR_SESSION`, and only with `--json` | As far as the caller's word does. A process cannot tell who reads its output, or if it goes to `jq` |
| Hooks | None. They send no code, so there is nothing to remember | `SessionStart` with the source `compact` or `clear` makes the daemon forget **every** session: the hook gets the agent's session id, which the MCP server does not know, and forgetting is always safe |

`SPOOR_SESSION` alone changes nothing on the CLI. With text output, `--session` and `--seen` are refused (exit 2): text is for people, and always shows everything.

### What comes back

`seen` (`--seen`; for MCP also `SPOOR_SEEN`, which sets the default):

- `refs` (default in a session) names known lines without their text. JSON: `in_context`, an array of lines and spans such as `["40-41","68"]`, for each file. MCP text: `[in context: src/a.rs:40-41,68, unchanged]`.
- `delta` leaves them out and only counts them. It means "not sent to this session yet", for whatever query. Lines that used to match and no longer do are not reported.
- `full` sends everything, and still remembers it.

A file that changed since the session was sent lines of it has `changed_since_sent` (text: `changed since it was sent`), and its lines are sent again.

`session` in JSON has `seen`, `verified` (false if nothing can be proven), `in_context_matches`, `in_context_files`, `changed_files`, and `unverified_files`, which are sent again for want of proof. It is there when it has something to say or the caller named `seen` or `session`. In text these are notes. Known lines count as shown, so the sum in §1 holds. They do not count towards `max_files` and `max_per_file`. Cursors do not depend on the session, and lists of files are neither shortened nor remembered.

### When a line is unchanged

All of this has to hold, and the daemon decides it after the search has read the files:

1. **The watch had no gap.** The daemon numbers each unbroken stretch of watching. A new number starts when the watcher overflows or fails, the journal forgets entries, the index is rebuilt, compacted or attached again, or `--fresh` finds a change that the watcher missed. If there are folders that cannot be watched, nothing is proven.
2. **The watcher saw no change of the file:** it has the same version in the index.
3. **The disk agrees.** The file has the same change time (ctime), modification time, size, inode and device. Programs cannot set the change time back, so this holds against `touch -r` and against a file moved into place. If the file changed while it was searched, or within 20 ms before, its status is not recorded.
4. **The line reads the same,** by a 64-bit fingerprint of the text as it was shown, so a line clipped elsewhere is sent again.

If the version, the modification time or the size is another one, the file *changed*. If only the proof is missing, it is *unverified*. A search without the daemon proves nothing.

This rests on a system that keeps change times. On a filesystem that does not, such as some network mounts, only the watch is left.

### What counts as sent

A reply counts only once it has arrived. The MCP server notes it when the next request comes in, and not if the request was cancelled or the worker was killed at the time limit. The CLI notes it after writing to stdout. A page whose text was cut counts as not sent.

The memory is in the daemon only and is never written to disk. It holds at most 64 pairs of session and repo, 2,000 files for each and 2,000 lines for each file, and goes after `SPOOR_REPO_IDLE_S` without use, with `spoor drop`, or when the daemon ends. Forgetting is always safe.

### Known limits

- The track can be lost while a search runs — a journal overflow is only seen in the drain that the recall itself makes, after the search was planned under the older watch. A page that straddles the loss still counts what the daemon judged: nothing of the older watch is called the same (a `Same` verdict across the gap is read as unproven), the files are sent again and counted under `unverified_files`, and the page itself is not remembered, so the next search is what proves things again.
- Of a compaction, spoor only knows what a `SessionStart` hook tells it with the source `compact` or `clear`. An agent without such a hook, or one that drops old tool results in silence, can get references to text it no longer has. The MCP instructions tell it to pass `seen=full` then, and `SPOOR_SEEN=full` turns this off for a host.
- Lines that the agent read with other tools are not known.
- `tests/test_session.py` has only been run on Linux.

New: `src/daemon/memory.blood` and `src/budget/context.blood`, both in existing modules, so the module graph is the same. The search reply has a new opcode (10). 11 to 13 recall, remember and forget.

## 12. Definitions at query time (v0.2, N2)

`spoor def` and the MCP `find_symbol` tool answer where a plain name is defined, or what a single file defines (`--outline` / `outline: true`), without adding a single byte to `<repo>/.spoor/`.

### How files are picked

A definition query uses the same routing as `search_code` except that when the daemon is available, `src/ask/ask.blood` calls `spoor.daemon.try_nominate` (existing `nominate_only` mode) instead of delegating regex matching. The index only names files containing the symbol text; the caller reads live files and runs the lexical scanner in `src/symbols/`. Outlines read only the requested file with no ignore/noise filtering. Nothing is cached between calls, so answers are never stale and the index stays unchanged.

### Language tiers

- **Tier 1** (language-specific patterns, solid confidence): Python, Go, Rust, Ruby, PHP, JavaScript/TypeScript, Kotlin, Swift, Blood, PowerShell, Shell (`sh`/`bash`/`zsh`, functions only), C# (`.cs`), C (`.c`, `.h`), and C++ (`.cc`, `.cpp`, `.cxx`, `.hh`, `.hpp`, `.hxx`).
- **Tier 2** (generic declaring-word patterns grouped by comment style — `//`, `#`, `--` — covering Java, Objective-C, Scala, Dart, Perl, Elixir, Lua, Haskell, SQL, and others): every match is marked `confidence: "low"` in JSON and `(low confidence)` in text.
- **Prose and data** (`.md`, `.json`, unknown extensions without a recognized shebang): yield no definitions.

`code_of` blanks comments, strings, raw/heredoc literals, and markup while preserving byte offsets so line numbers and column spans map directly back to the original file.

### Surface and contract

- CLI: `spoor def <name> [path] [options]` and `spoor def --outline <file> [options]`. Exit `0` when definitions are found, `1` when none (reporting mentions-without-definition and near-miss suggestions), `2` on usage error (pattern/path as name, `--scan --index`, directory passed to `--outline`, missing path).
- MCP: `find_symbol` accepts `name` (plain case-sensitive identifier) or `outline: true` with a file `path`, plus the same budget, cap, filter, `json`, `cursor`, and `overview` options as `search_code`. `find_symbol` does not touch session memory because definition results are concise.
- JSON contract `spoor.symbols/v1`: reuses the paging, token budget, stateless cursors, rollups, diagnostics, suggestions, freshness, and telemetry machinery of `spoor.search/v1`, with `total_definitions`, `kinds`, `files[].definitions[]` (`line`, `kind`, optional `in`, `name` when outline or suffixed Ruby name, `text`, optional `confidence: "low"`, `id`), and `mentions` when the name appears in files without a recognized definition.

### Known limits

- Lexical stripping and line/token patterns, not an AST: exotic macros, dynamically generated methods, or unusual formatting can be missed or misclassified, and Tier 2 results are explicitly marked low confidence.
- Names may have hyphens inside (`Append-Path`). In PowerShell and Shell a hyphen joins a name, so `Path` is not found in `Append-Path`; in other languages it is a minus.
- C and C++ share one family, because a `.h` file can be either. A function is a name with a type before it, balanced parentheses and a `{`, outside of other code. A prototype is none, and neither are `= default`, `= delete` and pure virtual functions.
- In C and C++, preprocessor lines are not read, so a `#define` defines nothing. Functions made or named by a macro are not found: `SYSCALL_DEFINE3(read, ...) {`, `TEST(Shop, Pays) {`. Neither are K&R parameter lists, functions that return a function pointer, operators, destructors, and file-level variables and constants.
- In C++, a member defined outside of its class (`Shop::pay`) is in the last qualifier. Without types a namespace there cannot be told from a class, so `void llvm::verify() {` is a method in `llvm`.
- In C#, a method needs a body (`{` or `=>`): members of an interface and abstract methods are not found. Neither are local functions, properties, fields, events, delegates, operators, destructors and namespaces. A constructor is a method with the name of its type. A use inside a `=>` body counts as in the type, not in the method.
- In C#, C and C++, each branch of an `#if` is read as if it were the only one, so a definition in two branches is found twice.
- PowerShell and Shell commands are called without parentheses, so such calls are classified as `reference`, not `call`.
- Names are matched as plain identifiers without type resolution; ambiguous names always report the total count and breakdown by kind first.

New: `src/symbols/` (`language.blood`, `code.blood`, `scan.blood`, `families.blood`, `symbols_tests.blood`), `src/define/define.blood`, `src/cli/def.blood`, `src/search/symbol.blood`, and `src/budget/symbols.blood`.

## 13. Ranked references and approximate callers/callees (v0.2, N3)

`spoor refs`, `spoor callers`, `spoor callees`, and the MCP `find_references` tool (`mode`: `refs`, `callers`, `callees`) classify whole-word occurrences of a plain symbol name at query time without adding anything to `<repo>/.spoor/`.

### How it works

1. `spoor.ask.nominate` picks candidate files through the daemon (`try_nominate`), the disk index, or a parallel scan — never bypassing freshness and never writing a symbol index.
2. `spoor.symbols.lex_of` returns stripped code bytes together with per-byte tags (`LEX_CODE`, `LEX_COMMENT`, `LEX_STRING`) of the same length as the file (`code_of` keeps an empty tag buffer with zero overhead for `find_symbol`).
3. `spoor.symbols.layout` runs the existing `Scan` with `record_spans: true` to capture body spans for matching definitions (`body_from..body_to`, including single-expression `=>` / `=` bodies) and `ScopeSpan` entries for enclosing functions and types (excluding Python/Ruby parameter lists from function body spans).
4. `spoor.symbols.analyze_file` classifies each line containing the whole-word symbol into the highest-priority kind present: `definition`, `call`, `reference`, `import` (including multi-line Python/Go import parens), `comment`, `string`, or `text` (for prose/data files), and attributes each non-definition hit to its innermost enclosing scope. In `callees` mode, it scans each matching definition body for non-keyword call sites (`receiver.method` when qualified by something other than `self`/`this`/`cls`/`super`/`Self`).

### Honesty and budget

- Every output (`refs`, `callers`, `callees`) in text and JSON (`spoor.refs/v1`, `approximate: true`) explicitly states how many definitions of the name exist across how many files and notes that matching is by name without type resolution.
- Output respects `--budget` (default 2,000 tokens), `--max-files`, `--max-per-file`, and `--max-line-chars`, reserving room for the freshness/usage stamp and always counting omitted references/callers/definitions/files.

New: `src/symbols/refs.blood`, `src/symbols/refs_tests.blood`, `src/refs/refs.blood` (`gather` is shared directly with N4 `explore`), and `src/cli/refs.blood`.

## 14. Budgeted symbol exploration (v0.2, N4)

`spoor explore <name> [path]` and the MCP `explore` tool answer "understand X before editing it" in a single budgeted call (default **1,000 tokens / 4,000 bytes**, half of CodeGraph's 8,130 B `explore` output).

### Single-pass design

`src/explore/explore.blood` invokes `spoor.refs.gather(rw, true)` once — one daemon nomination (0 bytes added to `<repo>/.spoor/`) and one file-read pass — and packs three sections from the gathered result:

1. **Definitions** (N2), attaching body callees only to callable kinds (`function`, `method`, `macro`) so large class bodies do not exhaust the budget.
2. **Callers** (N3), grouped by enclosing function in production-first order.
3. **Key references** (N3), up to 2 non-definition, non-call lines per file (imports, subclasses, references, comments, strings, docs) ordered by `(file_tier, kind.rank(), path, line)` for broad coverage across files.

### Budget and contract

- Output reserves `stamp_room` (200 B) for the freshness and usage stamp, trims lower-priority sections iteratively (`references` → `callers` → `callees` → `calls_per_caller` → `definitions`) until rendered output fits within the budget, and finishes text with `finish_text`.
- Text and JSON (`spoor.explore/v1`, `approximate: true`) always include the ambiguity note and exact counts for omitted definitions, callers, references, and distinct files (`shown_files + omitted.files == summary.total_files`).

New: `src/explore/explore.blood` and `src/cli/explore.blood`.

## 15. No symbol sidecar in v0.2.0 (C7 decision)

Candidate C7 / H1 asked whether to add an indexed symbol sidecar (`sym.bgi`) to speed up `find_symbol`, `find_references`, and `explore`. The anti-CodeGraph action plan allows `sym.bgi` only if query-time computation proves to be a bottleneck.

### Measurements (Blood 0.0.22 `--release`, warm daemon)

- **Index size delta:** Django `bb4be85` (7,109 files): `7,184,930 B` (+0 B vs N1). `synth51k` (51,006 `.rs` files): `6,081,959 B` (+6 B vs historical `6,081,953 B`). Post-query sizes unchanged.
- **Cold build / no-change re-index:** Django `567.8 ms` / `248.0 ms`; `synth51k` `1,029.8 ms` / `272.4 ms`.
- **Django CLI medians (7 runs):** `def get_wsgi_application` `5.16 ms` (`285 B`), `def --outline django/db/models/query.py` `6.29 ms` (`7,977 B`), `callees parse_datetime` `10.60 ms` (`649 B`), `callers parse_datetime` `10.74 ms` (`1,097 B`), `explore parse_datetime` `10.76 ms` (`2,598 B`), `callers get_response` `15.33 ms` (`4,159 B`), `explore get_response` `15.67 ms` (`3,994 B`), `def QuerySet` `22.23 ms` (`275 B`), `explore QuerySet` `29.27 ms` (`2,012 B`), `refs QuerySet` `33.65 ms` (`7,996 B`), `def save` `36.88 ms` (`4,182 B`), `def Model` `40.87 ms` (`3,125 B`), `callers save` `46.96 ms` (`6,184 B`), `explore save` `48.71 ms` (`3,911 B`).
- **`synth51k` CLI medians (5 runs):** selective `refs ZQX_NEEDLE_SYMBOL` `4.46 ms`, `explore ZQX_NEEDLE_SYMBOL` `4.87 ms`; worst-case 100%-corpus-wide `compute_total` (every single one of 51,006 files matches) `649.58 ms` (`def`) / `619.24 ms` (`explore`).
- **MCP 6-task eval (`bench/agent_eval.py --spoor-only`):** 6/6 PASS in 6 calls, `10,717 B` total (`explore QuerySet`: 1 call, `2,113 B`, `33 ms`, ≤ 4,065 B bar; warm MCP `find_symbol QuerySet` `23 ms`).
- **Idle daemon RSS (`v0.2.0` vs `v0.1.0`, same Blood 0.0.22 VM):** `VmRSS` `5,132 kB` vs `4,316 kB` (`+816 kB`), `RssAnon` `1,284 kB` vs `1,220 kB` (`+64 kB`), within the `+1 MB` guardrail.

### Decision and re-open criteria

**Do not build `sym.bgi` in v0.2.0.** Computing symbols, references, callers, callees, and `explore` at query time on top of `nominate_only` keeps `.spoor/` at +0 bytes, avoids any sidecar invalidation/staleness bugs across edits or daemon restarts, avoids adding cold-indexing cost, and already runs in 5–49 ms on Django (4–5 ms on selective queries in a 51k-file repo). Re-open C7 only if real multi-100k-file repositories show frequent symbol queries with >2,000 post-trigram candidates pushing median latency past ~200 ms.

## 16. Gated hook push and session link (v0.2, C6)

C6 adds two strictly gated push channels to `spoor hook` (zero spam, fail-open, never blocking edits) and closes the hook-session ↔ MCP-session gap left pending by C2 (§11).

### 1. Hook-session ↔ MCP-session link

Hooks receive the host's session id in stdin JSON (`session_id`, `sessionID`, or `conversation_id`, falling back to `SPOOR_SESSION`), while an MCP server uses `SPOOR_SESSION` or generates an anonymous `mcp-<hex>`. We never guess a session id from PID/PPID.

On `SessionStart` with `source` in `{"compact", "clear"}`, the hook resolves `repo_root` via `spoor.index.find_index_root(cwd)` and calls `OP_FORGET` (extended backward-compatibly: 0-byte payload = global forget; non-empty payload = `[str session][str repo]`). Inside `Memory.forget_scoped(session, repo)`, **every** branch advances `era` so racing `Remember` RPCs can never resurrect forgotten lines:

1. **Tier 1 (exact session match):** If `session` is non-empty and any seat in `m.seats` has `seat.session == session`, remove only seats belonging to `session` (other concurrent sessions in the same repo and other repos stay warm).
2. **Tier 2 (repo-scoped fallback):** Else if `repo` is non-empty (canonical indexed repo root), remove all seats for `repo` (handles hosts that do not pass `SPOOR_SESSION` into MCP, preserving sessions in other repos).
3. **Tier 3 (global fallback):** Else clear all seats (`m.forget()`).

**Known limit:** If a host does not set `SPOOR_SESSION` and a single anonymous MCP server searched a second repo before compacting inside Repo A, Tier 2 forgets Repo A only; setting `SPOOR_SESSION` links hook and MCP across all repos via Tier 1.

### 2. `SessionStart` hot map (`< 250 tokens`, cap `960 bytes`)

- Only fires in indexed repos (`find_index_root` succeeds); unindexed repos keep the existing behavior (silent under 2,000 files, `spoor index` hint at 2,000+ files without mutating the repo).
- Reads `base.bgi` (plus `delta.bgi` when present) directly via read-only `mmap`: 0 disk walks, 0 `stat` calls.
- Always keeps `"spoor index is active"` for compatibility, and appends a `hot map:` line only when live non-binary indexed files `>= 20` (`HOTMAP_MIN_FILES = 20`).
- Summarizes top 5 top-level areas/folders by file count, top 5 extensions by file count, and top 5 most recently modified files (`FileEntry.mtime_ns`), sanitized with `spoor.budget.one_line`, stopping strictly at `HOTMAP_MAX_BYTES = 960` (`< 250 tokens`).

### 3. Pre-edit fan-out guardrail (advisory only, never blocks)

Hooks listen on edit tools (`Edit`/`MultiEdit` for Claude, `replace_file_content`/`multi_replace_file_content` for Antigravity, `apply_patch` for Codex, `edit`/`edit_file`/`str_replace_editor` for Grok/Cursor, `edit`/`multiedit` for OpenCode, `patch`/`edit_file`/`edit` for Hermes) and pass a strict 5-stage gate (silent allow on any miss, error, or timeout):

1. Target file lies inside an indexed repo (`find_index_root`); never walks unindexed repos or starts the daemon.
2. Target file is a **Tier 1** language (`spoor.symbols.language_of(...).solid()`).
3. Target file is production code (`spoor.rank.path_class(rel) == spoor.rank.CODE`).
4. `old_text` contains a Tier 1 symbol definition (`function`, `method`, `class`, `struct`, `interface`, `trait`, `enum`, `type`) with `name.len() >= 4`, not starting with `_`, outside a small boilerplate stoplist (`main`, `init`, `drop`, `clone`, `default`, `from`, `into`, `fmt`, `hash`, `toString`, `equals`, `hashCode`), and its trimmed definition line is **not** preserved verbatim in `new_text` (skips body edits that only anchor on the signature). Checks at most 3 candidate names.
5. Read-only `spoor.index.nominate_mmap` plus whole-word disk verification (excluding the edited file), capped at `200` candidate files and a `120 ms` deadline, emits a concise advisory note (`<= 240 B`) **only** if verified `other_files >= 15`.

Advisory responses always allow the edit (`permissionDecision: "allow"` / `decision: "allow"` / `action: "allow"` with `additionalContext` or Antigravity `injectSteps`).

