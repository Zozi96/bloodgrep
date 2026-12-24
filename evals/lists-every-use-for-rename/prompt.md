---
tags: [bloodgrep, caps]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I'm renaming the function legacy_total in ./shop and I need to know everything it touches first. Use bloodgrep to find every file that uses it, and write files.txt with one line per file, as `<path relative to shop> <number of matching lines>`, sorted by path. Don't rename anything yet.
