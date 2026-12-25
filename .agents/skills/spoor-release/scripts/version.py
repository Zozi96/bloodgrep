#!/usr/bin/env python3
"""Keep every place that states spoor's version in step.

  version.py current        print the version the source declares
  version.py check [X.Y.Z]  list places that differ (exit 1 if any)
  version.py bump X.Y.Z     write X.Y.Z everywhere and close the changelog section
  version.py notes X.Y.Z    print that version's changelog section

`bump` works out every edit before it writes the first file, so a failure
changes nothing. It never commits, tags or pushes.
"""
import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
REPO = "https://github.com/Zozi96/spoor"
NUM = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"

JSON = r'"version": "{v}"'
# path -> regexes; {v} marks the version. Every regex must match at least once,
# so a file that changed shape is reported instead of skipped.
TARGETS = {
    # Source. release.yml refuses a tag that differs from the first two.
    "package.blood": [r'version: "{v}"'],
    "src/main.blood": [r'const VERSION: str = "{v}"'],
    "src/integrate/agents.blood": [r'\\"version\\": \\"{v}\\"'],
    "src/integrate/templates.blood": [JSON, r"(?m:^version: {v}$)"],
    # Plugin manifests
    "plugin.json": [JSON],
    ".agents/plugins/marketplace.json": [JSON],
    ".claude-plugin/marketplace.json": [JSON],
    ".claude-plugin/plugin.json": [JSON],
    ".codex-plugin/plugin.json": [JSON],
    ".cursor-plugin/marketplace.json": [JSON],
    ".cursor-plugin/plugin.json": [JSON],
    "integrations/hermes/plugin.yaml": [r"(?m:^version: {v}$)"],
    "integrations/opencode/package.json": [JSON],
    # Tests that assert the version
    "tests/test_install.sh": [r'"spoor {v}"', r"spoor[-:]{v}(?=-test\.tar|\.tar)"],
    "tests/test_wave4_v030.py": [
        r'"spoor {v}"',
        r"""assert '"{v}"' in""",
        r'"version: {v}"',
        r"""'version: "{v}"'""",
        r"VERSION == {v} ",
        r'VERSION == "{v}"',
    ],
    # Documentation
    "README.md": [
        r"badge/version-{v}-",
        r'alt="version {v}"',
        r"--version {v} ",
        r"SPOOR_VERSION={v} ",
    ],
    "website/docs/install.md": [
        r"--version {v} ",
        r"SPOOR_VERSION={v} ",
        r"# spoor {v}",
    ],
    "website/docusaurus.config.ts": [r"releases/tag/v{v}'", r"label: 'v{v}'"],
    "website/src/components/BloodAnatomy.tsx": [r'version: "{v}"'],
    "website/src/components/InstallStrip.tsx": [r"<span>v{v}, MIT"],
    "website/src/theme/Footer/Copyright/index.tsx": [r"spoor v{v} "],
    "website/package.json": [JSON],
    "website/package-lock.json": [r'"name": "spoor-website",\s+"version": "{v}"'],
}
# Files where older versions are history, not drift.
HISTORY = ("CHANGELOG.md", "BENCHMARKS.md", "REPORT.md", "bench/", "docs/adr/",
           "evals/", "website/data/benchmarks/", "website/package-lock.json")


def die(message):
    sys.exit(f"error: {message}")


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def key(version):
    return tuple(int(n) for n in version.split("."))


def read(path):
    try:
        return (ROOT / path).read_bytes().decode("utf-8")
    except FileNotFoundError:
        die(f"{path} is gone; update TARGETS in {Path(__file__).name}")


def matches(path, text):
    """Yield (start, end, version) of each stated version in a file."""
    for raw in TARGETS[path]:
        found = list(re.finditer(raw.replace("{v}", f"(?P<v>{NUM})"), text))
        if not found:
            die(f"{path}: nothing matches {raw!r}; update TARGETS in {Path(__file__).name}")
        for m in found:
            yield m.start("v"), m.end("v"), m["v"]


def current():
    path = "src/main.blood"
    return next(matches(path, read(path)))[2]


def drift(version):
    out = []
    for path in TARGETS:
        text = read(path)
        out += [f"{path}:{text.count(chr(10), 0, start) + 1}: {found}"
                for start, _, found in matches(path, text) if found != version]
    if not re.search(rf"(?m)^## \[{re.escape(version)}\] - ", read("CHANGELOG.md")):
        out.append(f"CHANGELOG.md: no section for {version}")
    return out


def sections(text):
    """Map each changelog heading to (heading start, body start, body end)."""
    heads = list(re.finditer(r"(?m)^## \[([^\]]+)\].*\n", text))
    links = re.search(r"(?m)^\[Unreleased\]: ", text)
    if not heads or heads[0][1] != "Unreleased" or not links:
        die("CHANGELOG.md: expected an [Unreleased] section first and an [Unreleased] link")
    ends = [h.start() for h in heads[1:]] + [links.start()]
    return {h[1]: (h.start(), h.end(), end) for h, end in zip(heads, ends)}


def close_changelog(text, version, date):
    found = sections(text)
    _, body, end = found["Unreleased"]
    pending = text[body:end].strip()
    if version in found:
        if pending:
            die(f"CHANGELOG.md has both a {version} section and [Unreleased] entries; merge them first")
        text = re.sub(rf"(?m)^## \[{re.escape(version)}\].*$", f"## [{version}] - {date}", text)
    elif not pending:
        die("CHANGELOG.md: [Unreleased] is empty; write the entries first")
    else:
        text = f"{text[:body]}\n## [{version}] - {date}\n\n{pending}\n\n{text[end:]}"

    order = list(sections(text))
    before = order[order.index(version) + 1:]
    link = f"{REPO}/compare/v{before[0]}...v{version}" if before else f"{REPO}/releases/tag/v{version}"
    text = re.sub(rf"(?m)^\[{re.escape(version)}\]: .*\n", "", text)
    return re.sub(r"(?m)^\[Unreleased\]: .*$",
                  f"[Unreleased]: {REPO}/compare/v{version}...HEAD\n[{version}]: {link}", text)


def bump(version, date):
    now = current()
    if key(version) < key(now):
        die(f"{version} is older than the current {now}")
    remote = git("ls-remote", "--tags", "origin", f"refs/tags/v{version}")
    if remote.returncode:
        die(f"cannot check the tags on origin: {remote.stderr.strip()}")
    if remote.stdout.strip() or git("tag", "--list", f"v{version}").stdout.strip():
        die(f"tag v{version} already exists; pick a new version")

    edits, replaced = {}, set()
    for path in TARGETS:
        old = new = read(path)
        for start, end, found in sorted(set(matches(path, old)), reverse=True):
            if found != version:
                replaced.add(found)
            new = new[:start] + version + new[end:]
        if new != old:
            edits[path] = new
    old = read("CHANGELOG.md")
    new = close_changelog(old, version, date)
    if new != old:
        edits["CHANGELOG.md"] = new

    for path, text in edits.items():
        (ROOT / path).write_bytes(text.encode("utf-8"))
        print(f"updated {path}")
    if not edits:
        print(f"everything already says {version}")
    for old in sorted(replaced, key=key):
        lines = [line for line in git("grep", "-nF", old).stdout.splitlines()
                 if not line.startswith(HISTORY)]
        if lines:
            print(f"\nstill mentions {old}; read each one, it may be history:")
            print("\n".join("  " + line[:160] for line in lines))


def notes(version):
    text = read("CHANGELOG.md")
    found = sections(text)
    if version not in found:
        die(f"CHANGELOG.md: no section for {version}")
    _, body, end = found[version]
    # Relative links only work inside the repository, not on the release page.
    print(re.sub(r"\]\((?!https?://|#|mailto:)(?:\./)?", f"]({REPO}/blob/v{version}/",
                 text[body:end].strip()))


def semver(value):
    if not re.fullmatch(NUM, value):
        raise argparse.ArgumentTypeError(f"{value!r} is not X.Y.Z (no leading v or zeros)")
    return value


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("current")
    sub.add_parser("check").add_argument("version", nargs="?", type=semver)
    b = sub.add_parser("bump")
    b.add_argument("version", type=semver)
    b.add_argument("--date", type=lambda s: datetime.date.fromisoformat(s).isoformat(),
                   default=datetime.date.today().isoformat(), help="release date, YYYY-MM-DD")
    sub.add_parser("notes").add_argument("version", type=semver)
    args = parser.parse_args()

    if args.cmd == "current":
        print(current())
    elif args.cmd == "bump":
        bump(args.version, args.date)
    elif args.cmd == "notes":
        notes(args.version)
    else:
        version = args.version or current()
        found = drift(version)
        if found:
            print(f"these do not say {version}:")
            print("\n".join("  " + line for line in found))
            sys.exit(1)
        print(f"every place says {version}")


if __name__ == "__main__":
    main()
