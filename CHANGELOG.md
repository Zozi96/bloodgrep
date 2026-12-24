# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Tier-1 symbol support for **PowerShell** (`.ps1`/`.psm1`/`.psd1` were not
  mapped at all before): `function`/`filter`/`workflow` definitions including
  scope prefixes (`script:`, `global:`, …) and `Verb-Noun` names, plus `class`
  and `enum` types. Comments (`#` and `<# #>`) and here-strings are handled.
- Tier-1 symbol support for **Shell**: functions defined as `name() {`,
  `function name {` or `function name() {`, including a brace on the following
  line (previously missed entirely).
- Tier-1 symbol support for **C#**: classes, structs, interfaces, enums and
  records with any modifier run, plus methods and constructors attributed to
  their containing type.
- Tier-1 symbol support for **C** and **C++** (one shared C-family scanner):
  structs/unions/enums with bodies, typedefs (including anonymous and
  function-pointer ones) and functions with the brace on the same or the next
  line; C++ adds namespaces, templates, out-of-line methods, `using` aliases
  and export macros between keyword and name (`class LLVM_ABI Module`).

### Changed

- Definition names may contain an internal hyphen, so `spoor def Append-Path`
  and `refs` work for PowerShell and Shell commands. In those two languages
  the hyphen joins name parts (`Path` does not match inside `Append-Path`);
  in code, member access and variables still end a hyphenated name.

## [0.2.0] - 2026-12-24

Design and measurements: [ADR-0005](docs/adr/0005-agent-output-contract-and-ranking.md) and [BENCHMARKS.md](BENCHMARKS.md).

### Added

- **Versioned JSON contract `spoor.search/v1`:** every match has a stable `id` (`<path>#L<line>`), and whatever a page leaves out is counted.
- **Ranked results:** definitions first, then other code, then tests, with vendored and generated files last. The order is the same through the daemon, `--no-daemon` and `--scan`. Choose it with `--order ranked|walk|recent`.
- **Stateless cursors:** `--cursor` continues a ranked result, and the page says so if files changed in between.
- **Rollups:** match counts by folder, extension and top files when a page leaves out most of a broad result. Groups come with a cursor that opens just that group. Control them with `--overview` / `--no-overview`.
- **Zero-result diagnostics:** an empty search reports the files it skipped (ignored, hidden, noise, binary, unreadable, outside the path) and the state of the index.
- **Near-miss suggestions:** up to 5 names that differ in case, word style or a typo, each looked up and given with its real match and file counts.
- **Batches:** `--also PATTERN` (MCP `also`) runs up to 10 searches in one call with one shared token budget and one deadline (`--timeout` on the CLI). Lines already shown by an earlier query are only referred to.
- **Working-set filters:** `--modified-since` and `--changed-this-session` limit a search to recently changed files and count what they leave out.
- **Telemetry:** `freshness` and `usage` in JSON report the index state, tokens, search and explanation time, and files ruled out by the index. `--stats` prints the cost on stderr for plain text, and `spoor status` shows the index generation.
- **Session memory:** the daemon remembers which lines an MCP session was sent and returns those proven unchanged as references, spending the saved budget on new lines. Anything not proven unchanged is sent again. Control it with `seen` (`refs`, `delta`, `full`), `session`, `SPOOR_SEEN` and `SPOOR_SESSION`; the CLI takes part only with `--json` and a named session.
- **Definitions at query time:** `spoor def NAME`, `spoor def --outline FILE` and the MCP tool `find_symbol`, with the JSON contract `spoor.symbols/v1`. Matches from generic language patterns are marked low confidence.
- **References, callers and callees:** `spoor refs`, `spoor callers`, `spoor callees` and the MCP tool `find_references`, with the JSON contract `spoor.refs/v1`. Matching is by name, without type resolution, and every result discloses how many definitions share the name.
- **Symbol exploration:** `spoor explore NAME` and the MCP tool `explore` combine definitions, callees, callers and key references in one call with a default budget of 1,000 tokens (`spoor.explore/v1`).
- **Hot map at session start:** in indexed repos, the `SessionStart` hook adds a summary of the main folders, file types and recently modified files, in under 250 tokens.
- **Pre-edit fan-out warning:** the `PreToolUse` hook warns when an edit changes the signature of a production definition that is referenced in 15 or more other files. It is advisory and never blocks the edit.
- **Session reset from hooks:** when an agent compacts or clears its context, the `SessionStart` hook makes the daemon forget what that session was sent, falling back to the repo and then to all sessions.

### Changed

- `--json` and MCP `search_code` now return ranked pages by default. Plain CLI text on stdout keeps its previous order and format unless `--order`, `--cursor` or `--overview` asks for pages.
- With `--json --files-only`, `matches` is now empty; it used to hold lines that the option promises to leave out.
- Plain `-l` output has a faster path.

### Fixed

- The bundled agent skill now gives `--` as the way to search for a pattern with a leading dash, and no longer makes outdated claims about subfolder searches, index freshness and the 2,000-file threshold.

## [0.1.0] - 2026-12-24

First release under the name **spoor**. The tool was formerly released as bloodgrep; versioning restarts here, and the bloodgrep-era releases and tags were removed. See [ADR-0004](docs/adr/0004-rename-to-spoor.md).

### Added

- Automatic index migration: on first use, an existing `<repo>/.bloodgrep/` is renamed to `<repo>/.spoor/` in place. The index format is unchanged, so no rebuild is needed.

### Changed

- **Breaking:** renamed bloodgrep to spoor everywhere: repository, binary and CLI, Blood package, MCP server, plugins, skills, hooks, agent integrations and docs site. Old GitHub URLs redirect.
- **Breaking:** environment variables `BLOODGREP_*` are now `SPOOR_*`, with no aliases.
- **Breaking:** the daemon runtime directory and recorded integration state are not migrated. Run `spoor setup` once after upgrading, and `spoor doctor` to verify.

### Fixed

- Subdirectory searches support `--fresh` together with `--no-daemon`.
- Daemon hardened against denial-of-service inputs, and the Hermes integration flow YAML corrected. (Both from the final pre-rename pull request, as listed in the GitHub release notes.)

[Unreleased]: https://github.com/Zozi96/spoor/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Zozi96/spoor/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Zozi96/spoor/releases/tag/v0.1.0
