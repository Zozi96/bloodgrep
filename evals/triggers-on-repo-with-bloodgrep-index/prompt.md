---
tags: [bloodgrep, trigger]
max_turns: 15
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill, Write, Bash]
---

Inspect ./service and list every file that defines a `handle_*` function (matching `export function handle_\w+`). Write the matching file paths to result.txt.
