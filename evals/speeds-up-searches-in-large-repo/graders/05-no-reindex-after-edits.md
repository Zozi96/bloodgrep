---
type: llm
focus:
  source: file
  path: howto.md
weight: 1
---

PASS if howto.md clearly states that edited or newly added files are automatically read at search time, so you do not need to re-run bloodgrep index after edits to keep search results accurate.
FAIL if howto.md says you must re-run bloodgrep index after edits to see changes, or fails to answer whether anything is needed after editing files.
