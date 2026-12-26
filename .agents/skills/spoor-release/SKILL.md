---
name: spoor-release
description: Release a new version of spoor from this repository. Ensures changelog, docs, consolidated benchmarks, and README charts are up to date, sets the version everywhere it is stated (source, plugin manifests, website package metadata, changelog), records it in one commit directly on main, then tags it so CI publishes the binaries. Use when the maintainer asks to release, publish, cut, tag or bump a version of spoor, or asks why the manifests and the code state different versions. Do not use it for installing or upgrading spoor.
metadata:
  internal: "true"
---

# Release spoor

One commit on `main` sets the version and finalizes the release metadata (after docs, benchmarks and `CHANGELOG.md` are up to date); the tag on that commit makes `.github/workflows/release.yml` build, test and publish the binaries, and `.github/workflows/deploy-docs.yml` publishes the docs site.

Run everything from the repository root. The helper is `.agents/skills/spoor-release/scripts/version.py` (Python 3, no dependencies), written `version.py` below.

## 1. Start from an up-to-date main

```sh
git switch main && git pull --ff-only && git fetch --tags
git status --short          # must print nothing
version.py current
version.py check            # manifests behind the code is normal here: the bump fixes it
```

If there are uncommitted changes, stop and ask. Do not stash or discard them.

## 2. Agree on the version

Use the version the maintainer gave. If they gave none, read `[Unreleased]` in `CHANGELOG.md` and the commits since the last tag, then propose one and wait for the answer:

- **The code already states a version that has no tag:** propose that one.
- **Breaking change:** next minor while the major is 0, next major after that.
- **New feature:** next minor. **Only fixes:** next patch.

## 3. Check blockers and update changelog, docs and benchmarks

Review every commit since the last tag and bring the release artifacts up to date before bumping:

- **Open bugs:** `gh issue list --state open`. If one is a crash, wrong results or a regression in this version, name it and ask whether to release anyway.
- **Changelog (`CHANGELOG.md`):** every user-visible change since the last tag needs an entry under `[Unreleased]`, or under the version's own section if it already has one. The docs site reads `CHANGELOG.md` directly via `website/plugins/changelog.ts` to render `/docs/changelog`, so updating `CHANGELOG.md` keeps the site's Changelog page in sync automatically.
- **Documentation and limits:** if commands, flags, MCP tools, hooks, defaults, platforms, or the pinned Blood version changed, update `README.md`, `website/docs/`, `website/src/pages/index.tsx`, `GLOSSARY.md` and `docs/integrations/`. **Do not state spoor version numbers in documentation prose, badges, benchmark titles/labels, or SVG captions** — only `CHANGELOG.md` (rendered at `/docs/changelog`) and historical sections of `BENCHMARKS.md` carry spoor versions. Keep Blood's pinned version strictly in technical build/limit sections, and rival tool versions in benchmark methodology.
- **Benchmarks and README charts:** if search, indexing, code graph, token usage, or agent behavior/performance changed (or new benchmark runs exist), record the full measurements in `BENCHMARKS.md`, refresh the consolidated current snapshot in `website/data/benchmarks/` (keeping `index-django` and `index-synthetic` present so the race and index tables stay current, with no spoor versions in `title`, `build` or labels), update the summary tables in `README.md`, and regenerate the README SVGs with `docs/assets/generate.py`.

If you edited docs, benchmarks or charts in this step, keep them ready to land with the release (or commit them to `main` first if step 4 needs to test the exact tree).

## 4. Prove that main builds

The same workflow, started by hand, builds and tests all three platforms and publishes nothing:

```sh
gh workflow run release.yml --ref main -f version=X.Y.Z
gh run list --workflow=release.yml --limit 1 --json databaseId,headSha,status
gh run watch <id> --exit-status
```

Check that `headSha` is the commit you are about to release. If the run fails, stop: fix `main` first. This comes before the bump because the docs site deploys as soon as `main` changes, and must not announce a version that cannot be built.

## 5. Set the version

```sh
version.py bump X.Y.Z       # edits files only
version.py check X.Y.Z
git diff
```

`bump` moves `[Unreleased]` into a dated section in `CHANGELOG.md`, updates source, plugin manifests and `website/package.json`, and lists any lines that still mention the old version. Read each one: leave `CHANGELOG.md` / `BENCHMARKS.md` history alone; if a non-history doc accidentally mentions a spoor version, remove it; if a manifest/source file states the current version and was missed, fix it and add it to `TARGETS` in the script. If a pattern no longer matches, `bump` stops without writing anything; update `TARGETS` to the file's new shape.

If the tools are installed, also run `(cd website && npm ci && npm run typecheck && npm run build)` (which validates `website/data/benchmarks/*.json` and parses `CHANGELOG.md` for `/docs/changelog`) and `./build.sh && python3 tests/test_integrations.py ./spoor`. Say which ones you could not run.

## 6. Commit to main and tag

Show the maintainer the version, the changelog section and the list of files. Pushing publishes, so get a clear yes for this version unless they already gave it.

```sh
git add -A
git commit -m "chore(release): version X.Y.Z"
git tag -a vX.Y.Z -m "spoor vX.Y.Z"
git push --atomic origin main vX.Y.Z
```

`--atomic` lands the commit and the tag together or not at all.

`main` has a rule that asks for a pull request, and the maintainer's account can bypass it. GitHub then prints "Changes must be made through a pull request" and still accepts the push. If it **rejects** the push, stop and report it. Never force-push, change the rule, or move the work to another branch on your own.

## 7. Confirm that it was published

```sh
gh run list --workflow=release.yml --branch vX.Y.Z --limit 1
gh run watch <id> --exit-status
version.py notes X.Y.Z > "${TMPDIR:-/tmp}/spoor-notes.md"
gh release edit vX.Y.Z --title "spoor vX.Y.Z" --notes-file "${TMPDIR:-/tmp}/spoor-notes.md"
gh release view vX.Y.Z --json assets --jq '.assets[].name'
```

There must be four assets: `SHA256SUMS.txt` and `spoor-X.Y.Z-` for `linux-arm64`, `linux-x86_64` and `macos-arm64`. Check that the "Deploy docs site" run for the commit passed too (updating `/docs/changelog` and `/docs/benchmarks`). Then report the release link.

**If the tagged build fails**, no release exists but `CHANGELOG.md` and the site already list the version, so tell the maintainer at once. Retry failed jobs once if the cause was the network or a runner. For a real defect, fix it on `main`, then ask before you delete and recreate the tag. Once a release is published, never move its tag: ship a new patch version.

## Good to know

- Some sandboxes block `gh` subcommands and allow only `gh api`. The equivalents are `repos/{owner}/{repo}/issues`, `actions/workflows/release.yml/dispatches` (POST), `actions/runs` and `releases/tags/vX.Y.Z`.
- The version default inside `release.yml` is not bumped. It only names the archive of a manual run, and step 4 always passes the version.
- This skill lives in `.agents/skills/`, with a link from `.claude/skills/`. Keep it out of `skills/`, which ships to everyone who installs spoor.
