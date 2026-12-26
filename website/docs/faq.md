---
sidebar_position: 10
description: "spoor FAQ: ripgrep scope, stale indexes, the daemon, platforms, the Blood pre-alpha pin, and full removal."
---

# FAQ

## Is spoor a ripgrep replacement?

<BloodStamp cut={1}>Not a full one</BloodStamp> For agent-driven search in indexed or large repositories, that is the
point. It is not a full `rg` replacement: no `--replace`, no inverted
matches, no PCRE lookaround. See [Status and limits](./limits.md). For one-off searches
in small unindexed directories it deliberately steps aside and scans
(or lets your existing tools work: the hook only redirects when an
index exists or the repo has 500+ files).

## Can a stale index hide a match?
<BloodStamp cut={2}>No</BloodStamp> The index only nominates candidates from stored facts (paths, mtimes,
sizes, trigrams); every reported match is verified against current file
content, and in daemon mode watch events drain before every query. The
one honest exception class is an edit that preserves both mtime and size;
`spoor index --rebuild` covers it.

## What happens to an index from an older version?
<BloodStamp cut={3}>It is rebuilt</BloodStamp> 0.3.0 changed the format, as 0.2.0 did. spoor notices the old index, scans
instead and says so, and the next `spoor index` rebuilds it.

## Is the daemon safe to leave running?
<BloodStamp cut={4}>Yes</BloodStamp> It binds only `127.0.0.1` on an ephemeral port, requires a 256-bit token
on every RPC (stored in a `0600` file inside a `0700` runtime directory),
detaches repos after 30 idle minutes, and exits after 15 idle minutes
with nothing attached. `spoor daemon stop` flushes all pending
changes before exiting.

## Which platforms are supported?
<BloodStamp cut={1}>macOS and Linux</BloodStamp> Prebuilt binaries: macOS arm64, Linux x86-64, Linux arm64. Windows uses
the same portable Blood APIs but has no prebuilt binary yet and is not
covered by CI: it builds and most of it works, but some tests still fail.

## Blood is pre-alpha. Does that make spoor risky?
<BloodStamp cut={2}>The version is pinned</BloodStamp> spoor pins Blood 0.0.23 exactly, ships as a single prebuilt binary
(nothing to compile for end users), and its entire behavior is covered by
unit, CLI, MCP, installer, integration, and parity suites that run on
three OS targets for every release.

## How do I remove everything spoor installed?
<BloodStamp cut={3}>Two commands</BloodStamp> `spoor setup --remove` undoes agent integrations;
`spoor uninstall` additionally stops the daemon and removes the
binary. `spoor drop <repo>` removes one repo's index.
