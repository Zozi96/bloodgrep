---
sidebar_position: 1
description: "spoor is indexed code search built for coding agents, written in Blood: mmap trigram index, global daemon, token-budgeted output, MCP server."
---

# Introduction

:::warning[Pre-alpha foundations, stated upfront]
spoor is written in Blood 0.0.23 (pre-alpha) and reads code as text, without
a parser or LSP. It is not a full ripgrep replacement: no PCRE lookaround,
no inverted matches, no replacement output. The complete list is on the
[Status and limits](./limits.md) page.
:::

**spoor** is indexed code search built for coding agents, written in
[Blood](https://github.com/anomalyco/blood). Agents search code constantly,
and they pay for it twice: in wall-clock time when every query re-scans the
whole tree, and in context window when results arrive unbounded. spoor
attacks both:

- **A compact binary `mmap` trigram index** (`base.bgi` + `delta.bgi`, in
  your user cache) nominates a small candidate set per query; matches
  are verified in parallel over current file content with a linear-time
  regex engine. The index stores facts, never verdicts: a stale index can
  over-include, it does not hide a match.
- **A code graph for zero tokens**, built in the same pass: callers, impact,
  import cycles and dead code, with a stated confidence on every edge.
- **Edits with a safety net**: renames and replacements across files start as
  a diff, and roll back if one fails.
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
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh

# Index a repository once
spoor index ~/code/my-repo

# Search it (routed through the daemon automatically)
spoor search 'fn handle_request' ~/code/my-repo

# Wire up your coding agents
spoor setup
spoor doctor
```

Whenever a valid index exists (including in a parent directory), `search`
uses it regardless of repo size. When no index exists and the repo is small,
or when broadened filters exceed the index scope, spoor degrades to a
scan and says so on stderr. Degradation is always declared, never silent.

## The name

A tracker reads the ground instead of walking the whole forest. An index
does the same for a repository.

<GroundPrint />

<NextPages
  pages={[
    {title: 'Install', sub: 'Prebuilt binary or source build', to: '/docs/install'},
    {title: 'Commands', sub: 'Flags, defaults and exit codes', to: '/docs/commands'},
    {title: 'How it works', sub: 'Index, daemon and budget', to: '/docs/how-it-works'},
  ]}
/>
