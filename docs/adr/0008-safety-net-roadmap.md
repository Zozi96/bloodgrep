# 0008: The safety net: roadmap for v0.4 to v0.6

- **Status:** Closed (2026-12-26): §1 "before the gate" items shipped in v0.3.2; §2–§5 and v0.5 hold dropped; §6 still stands.
- **Date:** 2026-12-25, accepted 2026-12-26, gate closed and §5 dropped 2026-12-26
- **Extends:** [0006-v03-architecture-and-roadmap.md](0006-v03-architecture-and-roadmap.md), [0007-hooks-that-do-not-decide.md](0007-hooks-that-do-not-decide.md)

> **Reopened / superseded prior decisions**
>
> - _Would have reopened [ADR-0007](0007-hooks-that-do-not-decide.md) §1 (dropped):_ the end-of-turn check (§3–§4) was dropped when the gate closed; hooks still carry no decision.
> - _Replaces [ADR-0006](0006-v03-architecture-and-roadmap.md) §9_ for the "before the gate" work shipped in v0.3.2. The post-gate v0.4–v0.6 roadmap below, including linked repositories (§5, [#29](https://github.com/Zozi96/spoor/issues/29)), is dropped pending a new roadmap ADR.

## Context

The goal for the next six months is that people use spoor. Fast indexed search, a **Code Graph** and few tokens are also what its rivals offer, some with tens of thousands of stars, so none of them is a reason to pick spoor.

The bet is one sentence: **the agent does not say "done" while the old name is still around.** A language server already reports broken imports and calls. It does not read the YAML, the CI job, the README, the dotted path in a string or the caller in another language. spoor has all of that text indexed.

### What v0.3.0 does today

One small Python repository, where the same function is also named in a dotted-path string, a test mock, a YAML task, a Markdown page and a TypeScript file:

| Change made outside `edit_code` | `changes --mode dangling` | What it missed |
|---|---|---|
| Function renamed | Nothing found | The import and the call too |
| Imported file deleted | The import | The dotted paths in a string, a mock and the YAML |
| Script deleted | Nothing found | The CI job that runs it |

- The first row contradicts the README. Both the CLI (`src/cli/changes.blood`) and MCP (`src/mcp/worker.blood`) take only deleted files from the **Journal**. `--mode symbols` does report the function as deleted, but that never reaches `dangling`. With `--removed-def charge_card` the import and the call are found. Fixed after v0.3.1 ([#25](https://github.com/Zozi96/spoor/issues/25)).
- Strings and comments are skipped by design, which also hides the TypeScript file. The YAML and the Markdown page are not reported even with `--removed-def`.
- The note before an edit does better: it named 6 other files, the YAML and the page included. But it comes before the change, and `sed -i` and `git mv` get no note.

### What is not known

Whether agents leave leftovers often enough to matter. The published benchmarks measure the tool with no model in the loop, so they cannot tell. A search found no study that measures it for renames.

## Decision

### 1. A gate before the bet

`bench/leftovers.py` gives Claude Code, without spoor, 30 renames, moves and removals in seven pinned open source projects, and looks for the old name afterwards.

- **Under 10% of the tasks with a leftover:** the problem is too rare. Sections 2 to 4 are dropped and the bet changes. Linked repositories (§5) are then decided again, because they report through what §2 builds.
- **10% or more:** go on.

Thirty tasks give a wide interval: 3 of 30 is compatible with anything from 3% to 26%. A result near 10% needs more tasks, not more runs of the same ones. The report prints the interval and says so.

Only the v0.4 items marked "before the gate" are built until then. The gate looks at one repository at a time, so it says nothing about leftovers in a linked one.

#### Gate run, 2026-12-25: no decision yet

The gate was run as [#26](https://github.com/Zozi96/spoor/issues/26) prescribes: Claude Code without spoor (the `stock` arm of `bench/leftovers.py`), model Sonnet at medium effort, one run per task, a $2 cap per run.

- **1 of the 30 tasks ended with a leftover: 3.3% of tasks, 95% interval 1% to 17%.** The one leftover was `move-django-lorem`, with 10 lines in `code`. Renames: 0 of 14. Moves: 1 of 8. Removals: 0 of 8. No leftover sat outside `code`, so none was of the kind a language server cannot see.
- Cost $3.67 in total, $0.12 per run. Two runs hit the 1,200 second limit on the first pass and were run again; both finished clean, so all 30 tasks are graded.
- The full report is in [#26](https://github.com/Zozi96/spoor/issues/26).

**The gate is not decided.** The point estimate is under 10%, but 10% lies inside the interval, so this run cannot tell a rare problem from one at the threshold. As §1 says, a result near 10% needs more tasks, not more runs of the same ones. Until a larger task set narrows the interval, sections 2 to 4 are neither dropped nor confirmed, and §5 is not decided again. The "before the gate" items of v0.4 go on as planned.

#### Gate run, 2026-12-26: 60 tasks, still no decision

The task set grew to 60 (45 direct, 15 compound) and the gate ran again under the same configuration. `move-django-lorem` also ran again: its definition had been corrected to look for the module path (`utils.lorem_ipsum`, `utils/lorem_ipsum`, `import lorem_ipsum`) instead of the bare name, so its first-run result was discarded and the task was re-graded.

- **2 of the 60 tasks ended with a leftover: 3.3% of tasks, 95% interval 1% to 11%.** Both leftovers are renames in the new tasks: `rename-sphinx-max-sig-len` (2 lines in `docs`) and `rename-sphinx-rst-prolog` (12 lines in `string`). Renames: 2 of 28. Moves: 0 of 16. Removals: 0 of 16. Direct tasks: 1 of 45. Compound tasks: 1 of 15.
- `move-django-lorem` ends **clean** under its corrected definition: the 10 lines graded as a leftover in the first run were local variables named `lorem_ipsum`, which the corrected patterns no longer count. No module-path reference to the old location survives.
- Cost of this run $4.98 for 31 runs; the gate has cost $8.57 over the 60 graded runs.
- The full report is in [#26](https://github.com/Zozi96/spoor/issues/26).

**The gate is still not decided.** The point estimate did not move and the interval narrowed, from 1% to 17% down to 1% to 11%, but 10% still lies inside it, so the combined run still cannot tell a rare problem from one at the threshold. Narrowing it further needs a still larger task set, not more runs of these 60. Until then, sections 2 to 4 are neither dropped nor confirmed, and §5 is not decided again. The "before the gate" items of v0.4 go on as planned.

#### Gate decision, 2026-12-26: single-repo safety net dropped

Although `any leftover` sits at 2 of 60 (`3.3%`, 95% interval `1% to 11%`, exact upper bound `11.4%`), the breakdown settles the product decision without spending another round on single-repo tasks:

- **`code` leftovers: 0 of 60 (`0.0%`, 95% interval `0% to 6%`).** The end-of-turn check in §3–§4, which only holds the agent on certain broken imports or calls, would not have fired once.
- **`in code, strings or config (may break)`: 1 of 60 (`1.7%`, 95% interval `0% to 9%`).** Already strictly below the 10% bar.
- **Moves and removals: 0 of 32 (`0 of 16` each).** Both surviving leftovers are renames in Sphinx (`rename-sphinx-max-sig-len`, 2 lines in `docs`, and `rename-sphinx-rst-prolog`, 12 lines in `string`).
- Reaching 10% on a 90-task set would require at least 7 leftovers in the next 30 tasks (`23%`) against 2 in the first 60.

**Why the premise missed.** The context contrasted spoor with a language server, which does not read strings, YAML, or documentation. Claude Code's baseline is not a language server: it is `rg`/grep, which already searches plain text, configuration, strings, and documentation across a single repository.

**Decision:**

- **Sections 2, 3, and 4 are dropped**, along with v0.4 items [#27](https://github.com/Zozi96/spoor/issues/27) and [#28](https://github.com/Zozi96/spoor/issues/28) and the v0.5 end-of-turn hold. [ADR-0007](0007-hooks-that-do-not-decide.md) §1 stands: hooks never decide.
- **The "before the gate" fixes stand** ([#25](https://github.com/Zozi96/spoor/issues/25), [#30](https://github.com/Zozi96/spoor/issues/30), [#31](https://github.com/Zozi96/spoor/issues/31), and the Windows trial record) and ship in the next patch release.
- **Linked repositories (§5, [#29](https://github.com/Zozi96/spoor/issues/29)) stay open for separate validation, not built yet.** `rg`/grep stays inside the working repository and cannot see a caller in a sibling `web` or `infra` repository, so the single-repo gate did not measure that gap. Before committing to `#29` or writing the next roadmap ADR, test cross-repo leftovers directly and/or compare `--arm spoor` against `stock` on cost, turns, and latency over the existing tasks.

#### Linked repositories and spoor-arm validation, 2026-12-26: #29 dropped

- **Phase 1 (`bench/linked_check.py`, $0):** on 10 pinned repositories, the self-definition filter in §5 dropped 5 of 5 polyglot mirrored types (`0` of `39` files kept because SDKs declare matching interfaces/types), 5 of 6 non-definition wire/CLI probes (`attributesToRetrieve`, `rankingRules`, `/experimental-features`, `/api/batch`, `addopts`) had 0 upstream **Definitions**, and `16.0%` (`64/400`) of sampled unrelated upstream **Definitions** triggered linked mentions.
- **Phase 2 (`bench/linked_leftovers.py`, [#29](https://github.com/Zozi96/spoor/issues/29)):** auditing the 7 `stock-aware` misses showed 6 were homonym or generated `dist/` false positives (`json.NewEncoder`, `json.NewDecoder`, `alert.AlertStatus`, go-openapi `BasicAuth`, `net/http` `TLSConfig`, and `pocketbase-js/dist/`). Across the 17 tasks with real downstream dependencies, `stock-aware` (3 lines in `CLAUDE.md`) had **`1/17` (`5.9%`)** genuine misses (below the `15%` drop threshold) versus **`15/17` (`88%`)** for `stock-hint` without the audit instruction. `#29` is closed as `wontfix`, and §5 is dropped.
- **Phase 3 (`bench/leftovers.py --subset compare20`, `spoor 0.3.2` vs `stock`) + `stream-json` traces:** `spoor` left `1/20` (`0/20` breaking) versus `2/20` (`1/20` breaking) for `stock`, and cut median wall time (`228.1 s -> 103.7 s`). Total cost was higher (`$3.49 -> $4.14`, `+18.6%`; `173 -> 213` turns, `+23.1%`), driven largely by `remove-django-prepend-www` (`6 -> 34` turns on a full `/tmp` tmpfs). Trace inspection of 3 clean runs surfaced preemptive `no_ignore`/`include_noise` scans (bypassing the **Index**), a `~3.3k`-token always-loaded MCP/rule footprint, Claude Code ignoring project-scoped `permissions.allow` in untrusted/headless workspaces, and missing `TMPDIR` isolation in `bench/leftovers.py`.

### 2. Two kinds of finding _(dropped)_

A **Dangling Reference** is certain or it is a mention:

| Kind | What it is | At the end of the turn |
|---|---|---|
| **Certain** | An import, call or path that resolved to what is now gone | Sends the agent back, once |
| **Mention** | The old name in a string, configuration, another language, a comment or documentation | Listed, never holds the agent |

- Past release notes are left alone.
- A name that is still defined somewhere else is never certain.
- A string or configuration path becomes certain only when it resolves in full to what is gone, such as `app.pay.charge_card`. This comes after the plain version has been measured.

### 3. A check at the end of the turn _(dropped)_

- It looks only at what changed since the turn began, through the **Journal**, so `sed`, `git mv` and other tools count.
- It holds the agent **once per turn**. If the finding is still there the second time, it is reported and the turn ends.
- With no **Index**, no daemon or an incomplete **Journal**, it says nothing and lets the turn end.
- It never approves or denies a tool call.

### 4. The same engine in all six agents _(dropped)_

Every agent gets the same note, the same findings and the same wording. How the agent is sent back depends on what each one offers. All six document a way:

| Agent | Mechanism | Limits |
|---|---|---|
| Claude Code | `Stop`: `decision: "block"` with `reason` | 8 in a row, `stop_hook_active` |
| Codex | `Stop`: `decision: "block"` with `reason` | `stop_hook_active`; the user must trust the hook |
| Grok Build (TUI) | `Stop`: `decision: "block"` with `reason` | 8 per turn, `stopHookActive` |
| Antigravity | `Stop`: `decision: "continue"` with `reason` | `continuationActive` |
| Hermes Agent | `pre_verify`: `action: "continue"` with `message` | 3 per turn, only after the agent edited code |
| OpenCode V2 | `experimental.idle` with `ctx.session.synthetic` | Experimental, the plugin must limit itself |

This comes from documentation and sources, not from running agents. Open points: whether OpenCode V1 and the Grok desktop app have an equivalent, and whether Grok's released version does what its guide says, which one outside test could not confirm. An agent that cannot be sent back gets the list only, and the capability matrix says so.

### 5. Linked repositories _(dropped)_

A name that goes away in `api` can stay in the `fetch` of `web` or in a job of `infra`. `spoor link ../web ../infra`, run in `api`, says that those are to be checked too. `spoor unlink` undoes it, and `spoor status` lists them.

- **Only after a change.** When a **Definition** or a file of `api` is renamed, moved or removed, `changes --mode dangling` and `workspace_changes` also look for the old name in the linked repositories. Every other command stays in its own repository; searching another one by its path already works.
- **Always a mention, never certain.** What is found there is listed by repository, with its own **Budget**, and never holds the agent. Without a graph across repositories spoor cannot prove that a line in `web` means the function in `api`.
- **Read only.** spoor never edits a linked repository, `rename_symbol` included.
- **One way.** The link goes from the repository that changes to the one to be checked.
- **Kept with the user, not in the repository.** Links live next to `integrations.json` in the user's state folder. If a repository could carry them, cloning one would be enough to make spoor read other folders.
- **Each repository keeps its own Index**, which the daemon can already hold side by side. One that is missing or has no **Index** is named in the answer, not skipped in silence.
- **Names that the linked repository defines itself are left out**, because its own lines most likely mean its own definition. The answer counts them.

Left out: knowing that an HTTP route, a queue or a package ties two repositories together. That needs a reader for each framework.

### 6. What stays, what waits

- **No AST, no language server, no embeddings.** The maintainer is open to breaking these rules, but this bet does not need to. Reopen AST or a language server if wrong holds stay above the limit in v0.5 because of name matching. Reopen embeddings if a benchmark with agents shows that spoor loses tasks for lack of search by meaning.
- **No more languages until v0.5.** The formats that matter now are YAML, TOML, JSON, Markdown and CI files.
- Speed and the **Architecture Map** may go on, but no release waits for them.

## Roadmap

### v0.4: see it _(closed at the gate)_

Tracked in [#24](https://github.com/Zozi96/spoor/issues/24).

Before the gate, because they are worth it either way:

1. Feed removed and renamed **Definitions** from the **Journal** into `dangling`, in CLI and MCP, with a test that renames without `--removed-def` ([#25](https://github.com/Zozi96/spoor/issues/25)): **done** (followed by [#30](https://github.com/Zozi96/spoor/issues/30) and [#31](https://github.com/Zozi96/spoor/issues/31), shipping in the next patch release).
2. Run the gate ([#26](https://github.com/Zozi96/spoor/issues/26)): **done — gate closed below threshold**.
3. Windows trial on Blood 0.0.23, whose Windows x64 build is experimental: **done, nothing published**. spoor builds and runs; search, index, daemon, symbols, references and `explore` work. Still failing on 2026-12-25: 29 of 272 unit tests (`uninstall` 12, `cli` 5, `hook` 4, `index` 3, `search` 2, and one each in `daemon`, `explain` and `files`) and four suites (MCP server, session memory, integrations, command line). The workflow was removed afterwards; commit `6c530ae` has it.

After the gate:

4. Mentions in strings, configuration, documentation and other languages, as a separate group with its own **Budget** ([#27](https://github.com/Zozi96/spoor/issues/27)): **dropped** by the gate.
5. A moved file is one change with an old and a new path, not a deletion ([#28](https://github.com/Zozi96/spoor/issues/28)): **dropped** by the gate (moves were 0 of 16).
6. Linked repositories (§5, [#29](https://github.com/Zozi96/spoor/issues/29)): **dropped** after Phase 1/2 audit (`1/17` genuine misses with 3 lines in `CLAUDE.md`, `0/39` mirrored polyglot type files kept by §5's self-def filter).

**Done when** the three rows of the table above are caught, and spoor finds at least 95% of the places that `leftovers.py` finds, on the same 30 tasks. For linked repositories: with `api`, `web` (TypeScript) and `infra` (YAML), renaming a function in `api` lists the line in each of the other two, writes nothing in them, and lists neither after `spoor unlink`.

### v0.5: hold it _(dropped)_

1. The check at the end of the turn, first where it is documented as stable, then OpenCode.
2. Each integration tested in the running agent, not only against its documentation.
3. A way to dismiss a finding for good, kept in the repository.

**Done when** at most 2% of the turns that change code are held for something that was not broken. If that cannot be met, the check only reports.

### v0.6: prove it and tell it _(superseded pending next roadmap ADR)_

1. `leftovers.py` with and without spoor, published with cost and time, whatever it says. The aim is half the leftovers or fewer.
2. The comparisons still missing: Claude Code with its language server plugin, Serena, `codebase-memory-mcp` and Semble.
3. Windows as a beta, once what the trial found is fixed and CI covers it.
4. A first page that shows one leftover being caught, and an install that ends with a finding in the user's own repository.

**Done when** someone who does not know the project can see it catch something within five minutes of installing.

## Consequences

- The gate can cancel most of this plan. That is its purpose: a round of agent runs costs less than two releases.
- Holding an agent for a false reason costs more trust than a missed mention. Hence one hold per turn, and only for what is certain.
- v0.4 grows by one feature that the gate does not measure. It is kept small: two commands, no new MCP tool and nothing that holds the agent.
- Six agents multiply the work of every change to the hooks. Sharing the engine keeps only the last step different.
- Others are close. A search turned up a Java tool, Lathe, with a rename that lists textual leftovers and a check at the end of the turn. What spoor adds is every language and format, and six agents.

## Open questions

- Which number says that people use it? Stars, downloads per release, or issues opened by others. spoor sends no telemetry, and this plan does not add any.
- The limits of 95%, 2% and half are proposals, to be adjusted once the gate gives real numbers.
- A git worktree has another root, so it starts without the links of the main checkout. Should it take them over?
