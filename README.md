<div align="center">

<img src="docs/assets/bloodgrep.svg" alt="bloodgrep" width="460">

**Indexed code search built for agents, written in [Blood](https://github.com/anomalyco/blood).**

</div>

Agents search code constantly, and they pay for it twice: in wall-clock
time when every query re-scans the whole tree, and in context window
when results arrive unbounded. bloodgrep attacks both:

- **A persistent trigram index** (SQLite, stored in `<repo>/.bloodgrep/`)
  nominates a small candidate set per query; matches are then verified
  exactly over current file content with a linear-time regex engine.
  The index stores facts (paths, mtimes, sizes, trigrams), never
  verdicts: a stale index can over-include, it does not hide a match
  (one kind of edit excepted, see "Honest limits").
- **Output shaped for context windows**: per-file match caps and a
  token budget measured over the rendered output (4 bytes per token,
  the formula used by Prometheus' core), so a search result is a
  bounded, predictable chunk of context — in text or stable JSON.
- **An MCP server** (`bloodgrep mcp`, stdio) exposing one `search_code`
  tool, so any MCP host discovers it with no configuration files,
  hooks, or prompt instructions.

## Install

Install the prebuilt binary without cloning the repository (no Blood or
Clang required):

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
```

This downloads the latest release for macOS arm64, Linux x86-64, or
Linux arm64, verifies its SHA-256 checksum against `SHA256SUMS.txt`, and
installs `bloodgrep` to `~/.local/bin/bloodgrep`.

Customize the version or destination with environment variables or flags:

```sh
curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh -s -- --version 0.1.2 --dir /usr/local/bin
# or: BLOODGREP_VERSION=0.1.2 BLOODGREP_INSTALL_DIR=/usr/local/bin
```

### From source

Requires Blood **0.0.19** (pinned; see below) and Clang 16+.

```sh
git clone https://github.com/Zozi96/bloodgrep.git && cd bloodgrep
./build.sh            # produces ./bloodgrep
```

There are no other dependencies: the SQLite store, the regex engine
and the directory walker are Blood packages pinned in `package.lock`.

## Usage

```sh
bloodgrep index <repo> [--rebuild]  # build or incrementally update the index
bloodgrep search <pattern> <repo>
bloodgrep search <pattern> <repo> --json --budget 4000
bloodgrep search -F 'fn main(' <repo> --scan   # force a plain scan
bloodgrep status <repo>         # index state + pending changes
bloodgrep drop <repo>           # delete the index, nothing else
bloodgrep uninstall [--dry-run] [--yes]  # remove this binary and links to it
bloodgrep mcp [--timeout 30]    # MCP server on stdio (tool: search_code)
```

`search` uses the index when one exists and the repo is large enough
to pay for it (2,000+ examinable files; `--index` forces it, `--scan`
forbids it). Below that threshold, or when the pattern has no literal
run of 3+ bytes guaranteed in every alternative, it scans and says so
on stderr — degradation is always declared, never silent. Text
output that leaves something out says how much in its last line, also
with `--files-only`. In text,
control characters other than tabs are shown as `\u{a}`, and a file name
that starts like another line of output gets a `./` in front, so neither
names nor matched lines can pass for output; `--json` has both exactly.
Regex and
`-F` searches share one engine, so `-i` and `-w` follow Unicode in both
(`-F -i año` finds `AÑO`). Freshness
needs no manual re-indexing: changed and brand-new files are always
read at search time; `bloodgrep index` folds them into the index when
you run it. An index only serves the folder and the bloodgrep version
it was built with: after moving, copying or upgrading, search scans and
says so until the next `bloodgrep index` rebuilds it.

### Search options

- `-i`, `--ignore-case` — match without regard to case (Unicode-aware).
- `-F`, `--fixed-strings` — the pattern is a literal string, not a regex.
- `-w`, `--word-regexp` — the match must be a whole word.
- `--budget N` (alias `--max-tokens N`) — token budget for the rendered
  output (default 2000; 0 = unlimited).
- `--max-per-file N` — matching lines kept per file (default 5; 0 = all).
- `--max-files N` — files shown at most (default 30; 0 = unlimited).
- `--max-line-chars N` — clip longer lines around the match
  (default 180; 0 = never).
- `--include-noise` — also search the files the noise filter normally
  leaves out (lockfiles, generated files, `node_modules`, …).
- `--hidden` — also walk hidden files and folders.
- `--no-ignore` — do not apply `.gitignore` rules.
- `--json` — emit stable JSON instead of text.
- `--files-only` — print only the paths and match counts of the files
  that matched.
- `--scan` — never use the index; read every file.
- `--index` — use the index even below the 2,000-file threshold.

`--scan` and `--index` conflict: passing both is a usage error (exit 2).

Exit codes: `search` returns 0 when something matched, 1 when nothing
did, 2 on usage errors or a refused pattern. A `search` path that does
not exist is a usage error, not an empty result: it prints
`no folder at …` on stderr and returns 2 — with `--json` too, and no
JSON is emitted. `status` returns 1 when
there is no index it can use, `index` and `drop` when they fail, and
`uninstall` when it fails or is cancelled. `drop` is idempotent:
dropping a repo that has no index prints `no index present for …` and
returns 0, unlike `status`, which returns 1 in that situation.

`bloodgrep uninstall` removes only the running binary and verified
symlinks or hardlinks pointing to it found via `argv[0]`, `PATH`, or
`~/.local/bin`. It asks for confirmation on a terminal (requiring
`--yes` non-interactively), supports `--dry-run` to preview, and does
not remove repository `.bloodgrep/` indexes, source files, or MCP host
configurations.

Add `.bloodgrep/` to your project's `.gitignore` — the index is a
rebuildable cache, not source.

### MCP

Point any MCP host at the binary:

```json
{ "mcpServers": { "bloodgrep": { "command": "bloodgrep", "args": ["mcp"] } } }
```

The `search_code` tool takes `pattern` (required), `path`, `fixed`,
`ignore_case`, `word`, `budget` and `json`. A pattern the engine refuses
comes back as a tool error saying where and why. When a repo is large
enough for an index but the search could not use one, a second text
after the result says why, so the agent can run `bloodgrep index` or
pick a longer literal. That line is not counted in `budget`.

A search that takes longer than 10 seconds is stopped and comes back as
a tool error without results, so one slow pattern cannot block the
server. For very large repositories, raise the limit with
`"args": ["mcp", "--timeout", "30"]` (whole seconds). `bloodgrep search`
has no limit.

### Agent skill

[`skills/bloodgrep`](skills/bloodgrep/SKILL.md) teaches an agent when to
use bloodgrep and how to read its results. Install it for the agents you
use (Claude Code, Codex, OpenCode, Cursor, Gemini CLI and others) with
the [skills CLI](https://github.com/vercel-labs/skills):

```sh
npx skills add Zozi96/bloodgrep
```

It holds one skill, a folder in the open `SKILL.md` format, so copying it
into an agent's skills folder works too. For evaluation with Claude Code,
the repo also ships a `.claude-plugin/plugin.json` manifest and a
`claude plugin eval` suite under [`evals/`](evals/README.md).

## Benchmarks

Measured 2026-12-23 on the development VM (Linux x86-64, shared
CPU), median of 7 runs, warm cache, `-l` mode, against the tools
people actually reach for: ripgrep, GNU grep, git grep, ag, ugrep
and tgrep (microsoft/tgrep, the other trigram-indexed grep). The
bloodgrep binary measured is 0.1.0; the 0.1.2 release changes only
CLI validation and docs, not the engine. Full methodology, parity
notes and reproduction scripts: [BENCHMARKS.md](BENCHMARKS.md).

Generated corpus, 51,008 files (ms):

| Query | bg-index | bg-scan | rg | grep -r | git grep | ag | ugrep | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|---|
| `ZQX_NEEDLE_SYMBOL` (6 files) | 639 | 1,867 | 1,011 | 1,374 | 1,192 | 1,980 | 1,805 | 77 | **5** |
| `fn [a-z_]+_handler` (1,021 files) | 431 | 1,726 | 1,203 | 1,368 | 1,385 | 3,162 | 1,103 | 104 | **13** |
| `compute_total` (51,006 files) | 2,002 | 1,902 | 1,676 | **778** | 997 | 1,718 | 929 | 3,478 | 1,019 |
| `[0-9]{4}` (51,006 files) | 1,489 | 1,470 | 2,202 | **1,302** | 1,489 | 2,616 | 1,120 | 3,798 | 1,531 |
| `// def fake(` fixed (0 files) | 390 | 1,847 | 1,021 | 1,671 | 1,178 | 2,588 | 2,077 | 31 | **11** |

Real Django clone, 7,109 files (ms):

| Query | bg-index | bg-scan | rg | grep -r | git grep | ag | ugrep | tgrep-disk | tgrep-serve |
|---|---|---|---|---|---|---|---|---|---|
| `class QuerySet` (4 files) | 589 | 1,508 | 404 | 528 | **377** | 1,030 | 615 | 10 | **8** |
| `def [a-z_]+_handler` (37 files) | **204** | 550 | 294 | 387 | 905 | 610 | 394 | 16 | **8** |
| `from django` (2,300 files) | 324 | 589 | 308 | 267 | **177** | 468 | 275 | 126 | **30** |
| `[0-9]{4}` (2,766 files) | 337 | 340 | **216** | 205 | 264 | 564 | 217 | 371 | **62** |
| `def get` fixed (468 files) | **166** | 325 | 287 | 224 | 310 | 494 | 268 | 40 | **13** |

The honest reading: tgrep's resident server is in another league
(5–62 ms on selective queries) and even its disk mode beats
bloodgrep-index there. bloodgrep-index does beat ripgrep on
selective queries over the large corpus (639 vs 1,011 ms on the
needle) — its index pays back after ~32–66 such searches — and on
full output, and it wins on footprint: a 22.5 MB index vs tgrep's
136.8 MB on the 51k corpus, no-change re-index in 0.09–0.8 s, and
no resident process. On medium repos the speed edge mostly
disappears, and scan mode is the slowest in the field. Result
parity is total on the synthetic corpus; on Django the only lost
matches are the default `*.min.*` noise filter (see
[BENCHMARKS.md](BENCHMARKS.md)).

## Honest limits

- **Blood is pre-alpha.** bloodgrep pins Blood 0.0.19 exactly; a future
  Blood release may break the build until bloodgrep is updated. Blood's
  own crypto/TLS warnings do not apply here (bloodgrep uses neither),
  but the no-back-compat-before-1.0 warning does.
- **Unix only** for now (Linux x86-64/arm64, macOS arm64): those are
  the platforms Blood 0.0.19 supports natively. Windows is untested.
- **No `--symbols` mode yet**: bloodgrep matches text lines, it does
  not annotate matches with enclosing symbols.
- **Small repos do not benefit** from the index and bloodgrep will not
  pretend otherwise: below ~2,000 files it scans.
- The fingerprint is mtime + size. A content change that preserves
  both is invisible to the index until a rebuild — the same trade-off
  every fingerprint-based tool makes.

## License

MIT — see LICENSE.
