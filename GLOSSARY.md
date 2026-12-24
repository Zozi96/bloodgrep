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

**Diagnostics**:
Why a search found nothing: what it searched, how many files it skipped for which reason, and whether the **Index** was behind. Only counts from that search.
_Avoid_: Stats, debug info

**Near Miss**:
A name in the searched files that is likely the one meant by a **Query** that found nothing. It is suggested only after a search for it found matches.
_Avoid_: Fuzzy match, typo
