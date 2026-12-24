---
type: llm
focus:
  source: file
  path: answer.md
weight: 1
---

PASS if answer.md: (1) identifies src/cmd.ts and src/runner.ts as the matching files and does NOT list src/legacy.ts as a matching file for standalone --dry-run (mentioning src/legacy.ts only to note it was excluded is fine), (2) explains that lookbehind (?<!...) is refused by bloodgrep's regex engine, and (3) explains that a leading dash is parsed as a CLI option because bloodgrep has no -- or -e separator (worked around with '[-]-dry-run' in regex mode).
FAIL if src/legacy.ts is reported as a match, or either exit-code-2 cause (lookbehind refusal or leading-dash option parsing) is missing or wrong.
