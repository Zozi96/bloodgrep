#!/usr/bin/env python3
"""Recall at a token budget: is the definition of a name on the first page?

Samples names that are defined exactly once in a repo and also used
elsewhere, searches each as a whole word with `--order ranked` and
`--order walk`, and counts how often the defining line is shown. The
definitions are found by Python's own parser (`ast`), not by spoor.

Usage: recall.py <python repo> [spoor_bin] [names, default 60] [seed, default 1]
"""
import ast
import collections
import json
import os
import random
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUDGETS = (500, 1000, 2000)


def definitions(root):
    """name -> [(path, line)], and name -> number of files that mention it"""
    defs, uses = collections.defaultdict(list), collections.Counter()
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if not f.endswith(".py"):
                continue
            path = os.path.join(folder, f)
            try:
                with open(path, encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
            except (SyntaxError, UnicodeDecodeError, ValueError):
                continue
            names = set()
            for n in ast.walk(tree):
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defs[n.name].append((path, n.lineno))
                elif isinstance(n, ast.Name):
                    names.add(n.id)
                elif isinstance(n, ast.Attribute):
                    names.add(n.attr)
                elif isinstance(n, ast.alias):
                    names.add(n.name.split(".")[-1])
            uses.update(names)
    return defs, uses


def main():
    root = os.path.abspath(sys.argv[1])
    spoor = sys.argv[2] if len(sys.argv) > 2 else os.path.join(REPO, "spoor")
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 60
    defs, uses = definitions(root)
    names = sorted(n for n, at in defs.items() if len(at) == 1 and uses[n] >= 10 and len(n) > 3)
    seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    names = random.Random(seed).sample(names, min(count, len(names)))
    print(f"{len(names)} names, each defined once and used in 10 files or more")
    for budget in BUDGETS:
        row = []
        for order in ("ranked", "walk"):
            hit = 0
            for n in names:
                out = subprocess.run([spoor, "search", n, root, "-w", "--json", "--order", order, "--no-daemon", "--budget", str(budget)],
                                     capture_output=True, text=True).stdout
                path, line = defs[n][0]
                hit += any(f["path"] == path and any(m["line"] == line for m in f["matches"]) for f in json.loads(out)["files"])
            row.append(f"{order} {hit}/{len(names)} ({100 * hit // len(names)}%)")
        print(f"budget {budget}: " + ", ".join(row))


if __name__ == "__main__":
    main()
