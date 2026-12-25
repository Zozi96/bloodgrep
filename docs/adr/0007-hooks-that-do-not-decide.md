# 0007: Hooks that redirect only to an equivalent search and never decide

- **Status:** Accepted
- **Date:** 2026-12-25
- **Extends:** [0003-agent-integrations.md](0003-agent-integrations.md), [0005-agent-output-contract-and-ranking.md](0005-agent-output-contract-and-ranking.md), [0006-v03-architecture-and-roadmap.md](0006-v03-architecture-and-roadmap.md)

> **Reopened / superseded prior decisions**
>
> - _Reopens [ADR-0005](0005-agent-output-contract-and-ranking.md) §16.3:_ advisory answers no longer say `allow`.
> - _Reopens [ADR-0003](0003-agent-integrations.md) §2 and [ADR-0006](0006-v03-architecture-and-roadmap.md):_ a search is redirected only when spoor finds what it would find and the agent may run spoor.
> - _Reopens [ADR-0003](0003-agent-integrations.md) §3:_ OpenCode, Hermes, Codex and the Grok desktop app get answers and files in the shape that they read.

## Context

A review of v0.3.0 against the agents themselves (Claude Code 2.1.358, Codex 0.180.0, OpenCode 1.19.6 and V2) and the sources of Codex, OpenCode, Grok Build and Hermes Agent found that the hooks did harm in three ways:

1. **Notes approved the call.** A **Dangling Reference** note carried `permissionDecision: "allow"`. In Claude Code that skips the permission prompt, so `rm` of a referenced file ran without asking, exactly when the note said to be careful.
2. **Redirects lost results.** `grep 'a\|b'` was sent on as it was, where spoor reads `\|` as a character and finds nothing. The same happened to searches of ignored, hidden or generated folders. They also traded a search that runs without a prompt for one that needs approval, which fails when nobody is there to give it.
3. **Several integrations did nothing.** Codex ignored the plugin's hooks, OpenCode refused the plugin (V1) or loaded it without hooks (V2), Hermes ignored the block, and the desktop app got hooks in Claude Code's format. The tests passed because they used payloads that no agent sends.

## Decision

### 1. A note carries no decision

Before a call, the hook answers in one of two ways: it denies a search it replaces, or it adds a note. A note is only text for the model. The agent's permission check runs as if spoor were not there.

| Agent | Note |
|---|---|
| Claude Code, Codex, Grok TUI | `hookSpecificOutput.additionalContext`, without `permissionDecision` |
| Antigravity | `decision: "allow"`, which hands over to its default policy, with the note as `reason` |
| OpenCode, Hermes | Kept by the plugin and added to that call's result, the only place the model reads |
| Grok desktop app | None: its pre-tool hook has no field for one |

### 2. Redirect only to an equivalent search

A redirect that finds less than the command it replaces is worse than no redirect. The rules:

- **Translate** what has an equivalent: POSIX basic patterns, each program's own flags, smart case, and the folder that the shell tool runs in.
- **Carry the scope over.** Tools that read dotfiles get `hidden`, which the **Index** covers at no cost. Ignored and generated files are left out on purpose, as they are what the **Budget** is protected from, and the message says so and names the options that add them.
- **Let it run** when in doubt, and when the **Index** holds no file that the call is after. That check reads only the file table.

### 3. Redirect only to a tool that may run

When Claude Code states a `permission_mode` other than `bypassPermissions` or `auto`, the hook reads its settings files, and redirects only if a rule allows the replacement and none denies it or asks first.

The hook does not approve spoor's tools itself. `Read(...)` deny rules do not apply to MCP tools, so that is the person's choice to make: `spoor setup --agent claude --allow-tools` adds rules for the five read-only tools, and nothing adds them silently.

### 4. One installation per agent

`spoor setup` skips Claude Code and Codex when the spoor plugin is enabled there, follows `CLAUDE_CONFIG_DIR`, and removes files that an older setup wrote and this one does not. OpenCode gets a single `plugins/spoor.js`, which both versions load without a config entry. Setup and doctor print the steps that only the person can take.

### 5. Tests use the payloads that agents send

Tool names, argument keys and answers in the tests come from the agents' sources. A test fails if a note carries a decision.

## Consequences

- In Claude Code, a new setup redirects no searches until its tools are allowed. Setup says so, with the command. Session start, the skill and the rule still point the agent to spoor.
- Allow rules passed on the command line are not visible to the hook, so those searches are not redirected.
- Some searches that were redirected now run as they are, such as `find .` and `fd name`, which also list folders.
- The Grok desktop app, the Grok TUI, Hermes and Antigravity were checked against their sources or documentation, not in a running agent.
