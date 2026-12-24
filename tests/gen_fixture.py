#!/usr/bin/env python3
"""Generate the bloodgrep integration fixture repos.

Usage: gen_fixture.py <dir>         small fixture (gitignore, binary, UTF-8)
       gen_fixture.py --big <dir>   2,100-file repo (crosses the index threshold)
Deterministic content; needles are unique tokens tests can grep for.
"""
import os
import sys

NEEDLE = "BLOODGREP_NEEDLE"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def small(root):
    os.makedirs(os.path.join(root, ".git"), exist_ok=True)  # repo marker: .gitignore applies (rg semantics)
    write(os.path.join(root, ".gitignore"), "ignored/\n*.log\n!keep.log\n")
    write(os.path.join(root, "src/main.rs"),
          f"fn main() {{ let {NEEDLE.lower()}_count = 1; println!(\"{NEEDLE}\"); }}\n")
    write(os.path.join(root, "src/lib.rs"),
          f"pub fn helper() -> i32 {{ 7 }} // {NEEDLE} lives here too\n")
    write(os.path.join(root, "docs/readme.md"),
          f"# Title with accents\n\nThe quick brown fox — {NEEDLE} in UTF-8: áéíóú ñ\n")
    write(os.path.join(root, "ignored/secret.rs"), f"// {NEEDLE} must NOT be found\n")
    write(os.path.join(root, "debug.log"), f"{NEEDLE} in an ignored log\n")
    write(os.path.join(root, "keep.log"), f"{NEEDLE} in a negated log (found)\n")
    write(os.path.join(root, "dir with spaces/file name.rs"), f"// {NEEDLE} with spaces\n")
    blob = os.path.join(root, "bin/blob.bin")
    os.makedirs(os.path.dirname(blob), exist_ok=True)
    with open(blob, "wb") as fh:
        fh.write(b"\x00\x01" + NEEDLE.encode() + b"\x00binary")
    write(os.path.join(root, "sub/inner.py"), f"# {NEEDLE} in python\nx = 1\n")


def big(root, n=2100):
    os.makedirs(os.path.join(root, ".git"), exist_ok=True)
    write(os.path.join(root, ".gitignore"), "gen/\n")
    for i in range(n):
        d = os.path.join(root, f"pkg{i % 50:02d}")
        body = f"// file {i}\npub fn func_{i}() -> u64 {{ {i} }}\n"
        if i == 1234:
            body += f"pub const SPECIAL: &str = \"{NEEDLE}_BIG\";\n"
        write(os.path.join(d, f"file_{i:04d}.rs"), body)
    write(os.path.join(root, "gen/skipped.rs"), f"// {NEEDLE}_BIG in ignored dir\n")


if __name__ == "__main__":
    if sys.argv[1] == "--big":
        big(sys.argv[2])
    else:
        small(sys.argv[1])
    print("fixture written")
