# bloodgrep plugin eval suite

These cases evaluate the `bloodgrep` skill with `claude plugin eval` against a no-plugin baseline.

## Prerequisites

- Claude Code **v2.1.269** or later (`claude --version`)
- `bloodgrep` binary available on `PATH` (for cases that execute CLI searches or indexing)
- On Linux, OS sandbox packages required when granting `Bash`: `bubblewrap` and `socat` (on Windows, run under WSL2)

## Validate offline

```sh
claude plugin validate --strict .
```

## Run the suite

Full two-arm suite (with and without plugin):

```sh
claude plugin eval . --scaffold --allow-tools Bash Write Edit
```

Quick single-case iteration:

```sh
claude plugin eval . --case <name> --runs 1 --ablation none --scaffold --allow-tools Bash Write Edit
```

Free negative-trigger check (no scaffold or shell grant needed):

```sh
claude plugin eval . --tag negative-trigger --runs 1
```

Results and HTML reports are written to `evals/results/` (git-ignored).
