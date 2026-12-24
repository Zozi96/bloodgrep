---
tags: [bloodgrep, index]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

I'm going to run lots of bloodgrep searches in ./mono today, mostly for things in packages/billing, and they feel slow. Set it up so they are fast. Then write howto.md with the exact command I should use to find where InvoiceLedger is defined in billing, and tell me if I have to do anything after I edit files.
