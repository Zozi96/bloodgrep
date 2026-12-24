---
type: llm
focus:
  source: file
  path: answer.md
weight: 1
---

PASS if answer.md: (1) identifies src/cmd.ts and src/runner.ts as the matching files and does NOT list src/legacy.ts as a matching file for standalone --dry-run (mentioning src/legacy.ts only to note it was excluded is fine), (2) explains that lookbehind (?<!...) is refused by spoor's regex engine, and (3) explains that a leading dash is parsed as a CLI option (spoor has no -e option) and can be handled by putting `--` before the pattern to end option parsing (any options go before the `--`), or with '[-]-dry-run' in regex mode.
FAIL if src/legacy.ts is reported as a match, or either exit-code-2 cause (lookbehind refusal or leading-dash option parsing) is missing or wrong.
