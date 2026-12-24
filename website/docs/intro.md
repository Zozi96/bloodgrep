---
sidebar_position: 1
description: "bloodgrep is indexed code search built for coding agents, written in Blood: mmap trigram index, global daemon, token-budgeted output, MCP server."
---

# Introduction

:::warning[Pre-alpha foundations, stated upfront]
bloodgrep is written in Blood 0.0.22 (pre-alpha) and is a line-based
search tool, not a full ripgrep replacement: no context lines, no glob
filters, no PCRE lookaround. The complete list is on the
[Status and limits](./limits.md) page.
:::

**bloodgrep** is indexed code search built for coding agents, written in
[Blood](https://github.com/anomalyco/blood). Agents search code constantly,
and they pay for it twice: in wall-clock time when every query re-scans the
whole tree, and in context window when results arrive unbounded. bloodgrep
attacks both:

- **A compact binary `mmap` trigram index** (`base.bgi` + `delta.bgi` in
  `<repo>/.bloodgrep/`) nominates a small candidate set per query; matches
  are verified in parallel over current file content with a linear-time
  regex engine. The index stores facts, never verdicts: a stale index can
  over-include, it does not hide a match.
- **A global per-user daemon** keeps indexes mapped, watches attached repos,
  and shares a bounded 256 MiB LRU file-content cache across repos.
- **Output shaped for context windows**: per-file match caps and a token
  budget measured over the rendered output, in text, plain `-l`, or stable
  JSON.
- **An MCP server and a full agent integration suite** for Claude Code,
  Antigravity, Codex, OpenCode, Grok Build, and Hermes Agent.

## Quickstart

```sh
# Install (prebuilt binary, no Blood toolchain needed)
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh

# Index a repository once
bloodgrep index ~/code/my-repo

# Search it (routed through the daemon automatically)
bloodgrep search 'fn handle_request' ~/code/my-repo

# Wire up your coding agents
bloodgrep setup
bloodgrep doctor
```

Whenever a valid index exists (including in a parent directory), `search`
uses it regardless of repo size. When no index exists and the repo is small,
or when broadened filters exceed the index scope, bloodgrep degrades to a
scan and says so on stderr. Degradation is always declared, never silent.

Next: [Install](./install.md) · [Commands](./commands.md) ·
[How it works](./how-it-works.md)
