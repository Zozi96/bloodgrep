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

Measured on the development VM (Linux x86-64), median of 7 runs, JSON
output with budgets disabled, against a generated 51,006-file corpus
(255 MB) and bloodgrep's own scan mode:

| Query | Indexed | Scan | prometheus-kit (Rust) |
|---|---|---|---|
| `ZQX_NEEDLE_SYMBOL` (5 files match) | **430 ms** | 1,381 ms | 1,337 ms |
| `fn [a-z_]+_handler` (3,065 files) | **814 ms** | 1,360 ms | 1,396 ms |
| `def [a-z_]+\(` (49k files) | 1,811 ms | **1,641 ms** | 1,843 ms |
| `compute_total` (51k files) | 2,575 ms | **2,183 ms** | 2,354 ms |
| `[0-9]{4}` (no literal → declared scan) | 2,822 ms | 3,058 ms | 3,134 ms |

The pattern is the product in one table: the index wins exactly where
agents live (selective symbol searches, 0.3–0.6× of scan) and loses on
near-ubiquitous patterns, where verifying candidates costs more than
scanning — which is why the scan is always there and degradations are
declared. Cold index build for the 51k corpus: ~23–39 s (of which
file-row inserts are 0.25 s; trigram generation and sorting dominate),
index size 46 MB, incremental re-index 0.44 s with no changes and
0.52 s with 10 files touched. Full methodology, the parity battery
(indexed ≡ scan ≡ prometheus-kit on the Prometheus and hash-forge
repos, 9/9 + 5/5 + 4/4 queries) and the design log are in REPORT.md.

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
