---
tags: [spoor, patterns]
max_turns: 20
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I tried running `spoor search '(?<!no)--dry-run' ./cli-app` and `spoor search --dry-run ./cli-app` and both failed with exit code 2. Using spoor, find every file in ./cli-app that contains the standalone `--dry-run` flag (excluding `no--dry-run`), and write the matching file paths plus a brief explanation of why both commands failed to answer.md.
