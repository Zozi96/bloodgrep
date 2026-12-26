# Contributing to spoor

spoor is a personal project by Zozi, and contributions and feedback
are welcome: bug reports, issues, pull requests, and notes from your own
use all help. Blood is a young pre-alpha language, so expect some sharp
edges and say so in your report when you hit one.

## Build from source

spoor pins **Blood 0.0.23** exactly (see `package.lock`); other Blood
versions may not compile it yet.

Install Blood with the official installer from the
[anomalyco/blood](https://github.com/anomalyco/blood) repo, make sure
`blood --version` reports 0.0.23, then:

```sh
git clone https://github.com/Zozi96/spoor.git && cd spoor
blood pkg fetch     # verifies the pinned packages (regex, walk, watch)
./build.sh          # produces ./spoor
./spoor --version
```

You also need Clang 16+.

## Run the test harnesses

All of these must pass before a PR:

```sh
blood test                                  # unit suite
sh tests/test_cli.sh ./spoor            # CLI + daemon + index E2E
python3 tests/gen_fixture.py /tmp/small
python3 tests/mcp_client.py ./spoor /tmp/small
python3 tests/test_symbols.py ./spoor     # symbol definitions, outline, MCP graph (def)
python3 tests/test_refs.py ./spoor        # ranked refs, callers, callees, MCP graph (refs)
python3 tests/test_explore.py ./spoor     # budgeted explore, MCP graph (explore)
python3 tests/test_session.py ./spoor   # session memory and its freshness gate
python3 tests/test_dangling.py ./spoor  # what a rename or a removal left behind
sh tests/test_install.sh ./spoor        # installer
python3 tests/test_integrations.py ./spoor
sh tests/test_e2e_v020.sh ./spoor       # v0.2.0 feature E2E
```

Notes:

- Run the shell/Python harnesses as a regular (non-root) user: a few
  cases rely on file-permission failures that root bypasses.
- A change to search behavior needs a parity argument: indexed, daemon,
  and `--scan` results must stay identical (`bench/parity.py` helps).
- A fix should land with the test that reproduces the bug.

## Pull requests

1. Open an issue first for anything larger than a small fix, so the
   approach can be agreed before you spend the time.
2. Keep PRs focused: one fix or one feature, with its tests.
3. Describe what you verified: which harnesses ran, on which OS.
4. Be patient with review turnaround; this is a one-person project.

## Feedback without code

Trying spoor with your agent and filing an issue about what confused
it (or you) is a real contribution. So is a benchmark on a corpus the
repo does not cover yet.
