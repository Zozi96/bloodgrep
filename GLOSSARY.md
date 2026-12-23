# bloodgrep

Code search for agents: an index suggests which files could match, and every reported match is checked against current file content.

## Language

**Query**:
What to look for: a pattern plus its matching rules (literal, ignore case, whole word). It excludes limits, output format and which files to walk.
_Avoid_: Cfg, search config

**Required Text**:
The set of texts of which every line matching a **Query** contains at least one. A **Query** may have none that can be named.
_Avoid_: Run, literal run
