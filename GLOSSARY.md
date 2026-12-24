# spoor

Code search for agents: an index suggests which files could match, and every reported match is checked against current file content.

## Language

**Query**:
What to look for: a pattern plus its matching rules (literal, ignore case, whole word). It excludes limits, output format and which files to walk.
_Avoid_: Cfg, search config

**Required Text**:
The set of texts of which every line matching a **Query** contains at least one. A **Query** may have none that can be named.
_Avoid_: Run, literal run

**Index**:
What is remembered about a repo's files since they were last indexed. It can rule files out of a search, but it never decides that a line matches.
_Avoid_: Store, cache, database

**Nomination**:
The files a search still has to read for a **Query**, because the **Index** cannot rule them out.
_Avoid_: Candidates, hits

**Scan**:
A search that reads every file, because no **Index** was wanted or none could help.
_Avoid_: Fallback, full search

**Budget**:
The most text a search may show. What does not fit is left out and counted, never dropped in silence.
_Avoid_: Limit, truncation

**Piece**:
What a page shows or leaves out as a whole: neighbouring matching lines of one file, or one file when files are asked for.
_Avoid_: Hit, window, chunk

**Cursor**:
Where to go on in a result, or which group of a **Rollup** to open. It holds no state: the same search runs again and skips the **Pieces** already served.
_Avoid_: Token, page number

**Rollup**:
Counts of a result by folder, by extension and for the files with the most matches, shown when a page leaves most files out.
_Avoid_: Facets, summary

**Session**:
One context that reads results: an MCP connection, or whoever a caller names. What one **Session** was sent says nothing about another.
_Avoid_: Conversation, user, client

**In Context**:
Said of a line that a **Session** was sent and that is proven unchanged since. It is named or counted instead of sent again; a line without that proof is always sent.
_Avoid_: Cached, seen, duplicate

**Diagnostics**:
Why a search found nothing: what it searched, how many files it skipped for which reason, and whether the **Index** was behind. Only counts from that search.
_Avoid_: Stats, debug info

**Near Miss**:
A name in the searched files that is likely the one meant by a **Query** that found nothing. It is suggested only after a search for it found matches.
_Avoid_: Fuzzy match, typo

**Definition**:
A line recognized at query time as declaring a named class, type, function, method, module, macro, or top-level constant or variable, found in live file contents without adding anything to the **Index**.
_Avoid_: Symbol table, AST node

**Reference**:
A whole-word occurrence of a plain symbol name classified at query time (`definition`, `call`, `reference`, `import`, `comment`, `string`, or `text`) and grouped by enclosing scope, always matched by name without type resolution.
_Avoid_: Call graph edge, semantic usage

### v0.3 terms (planned, [ADR-0006](docs/adr/0006-v03-architecture-and-roadmap.md))

**Code Graph**:
The persistent, zero-LLM-token sidecar (`graph.bgi` + `graph_delta.bgi`) built in a single pass with `base.bgi` and updated live by the daemon watcher. It stores **Definitions**, resolved imports, inheritance edges, and call edges for `<5 ms` structural queries without embeddings or external AST dependencies.
_Avoid_: Knowledge graph, AST database, GraphRAG

**Edge Confidence**:
The explicit certainty tag carried by every **Code Graph** edge (`import_resolved`, `scope_resolved`, or `name_match`), distinguishing resolved relationships from name-only matches.
_Avoid_: Accuracy score, certainty

**Journal**:
The daemon's bounded in-memory record of files added, modified, and deleted while watching a repository, paired with symbol signature snapshots to answer `workspace_changes` and `impact --changed` queries.
_Avoid_: Audit log, git history, diff cache

**Dangling Reference**:
An import, call, or symbol mention that points to a deleted file or a removed/renamed **Definition**, surfaced by `workspace_changes`, hooks, or post-edit verification.
_Avoid_: Compile error, lint error

**Surgical Read**:
A **Budget**-bounded read (`read_code` / `spoor read`) that fetches only a **Definition** body, a ±N line window around `<path>#L<line>`, or a file outline instead of reading the whole file, tracked in **Session** memory.
_Avoid_: File dump, cat

**Structured Edit**:
An **Index**- and **Code Graph**-aware write operation (`rename_symbol`, `batch_replace`, `edit_symbol`, `insert_after_symbol`) guarded by optimistic file checks, rollback, synchronous daemon/graph refresh, and post-edit **Dangling Reference** checks.
_Avoid_: Refactoring engine, general editor

**Edit Plan**:
The unified-diff preview produced when a multi-file **Structured Edit** runs with `dry_run=true` (the default), carrying the precondition identity required before applying writes to disk.
_Avoid_: Patch file, transaction log

**Architecture Map**:
The deterministic, zero-LLM-token summary (`arch_map` / `spoor arch`) of a repository's hubs (ranked by degree/PageRank) and module communities computed directly from the **Code Graph**.
_Avoid_: AI wiki, LLM summary

