#!/usr/bin/env python3
"""Large reproducible synthetic corpus: 51,006 .rs files, ~200 MB.

Query design (verifiable):
- Q1 needle:      ZQX_NEEDLE_SYMBOL      -> 6 files (i % 10201 == 0, i = 0..n-1)
- Q2 regex mid:   fn [a-z_]+_handler     -> ~1,021 files (i % 50 == 0: `pub fn special_handler`)
- Q3 ubiquitous:  compute_total          -> 51,006 files (definition + call in all files)
- Q4 no literal:  [0-9]{4}               -> 51,006 files (2024 / 1234 in all files)
- Q5 fixed:       // def fake(  (-F)     -> 0 files: generated lines are
  `// def fake_{i}(x):`, so the exact literal does not appear; the query
  measures a zero-result search (empty-set parity across tools).
Ignored: gen_ignored/skip.rs contains the needle (via .gitignore, must not count).
Usage: gen_corpus.py <dir> [n=51006]
"""
import os, sys
root = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 51006
os.makedirs(os.path.join(root, ".git"), exist_ok=True)
with open(os.path.join(root, ".gitignore"), "w") as fh:
    fh.write("gen_ignored/\n*.log\n.bloodgrep/\n.tgrep/\n")
tmpl = """// module {i} - copyright 2024, revision 1234
use std::collections::HashMap;

pub fn entry_{i}(input: &str) -> u64 {{
    let value = compute_total(input.len() as u64, {i});
    let mut total = value;
    for k in 0..16 {{
        total += (k as u64) * 3 + {i} % 97;
    }}
    // padding line to reach realistic file size 0123456789 abcdefghij
    // second padding line with common words: function return value result
    total
}}

pub fn compute_total(a: u64, b: u64) -> u64 {{ a + b * 2 }}

fn helper_{i}() -> i32 {{ {i} }}
"""
for i in range(n):
    d = os.path.join(root, "src", f"pkg{i % 200:03d}")
    os.makedirs(d, exist_ok=True)
    body = tmpl.format(i=i)
    if i % 10201 == 0:
        body += '\npub const SYM: &str = "ZQX_NEEDLE_SYMBOL";\n'
    if i % 50 == 0:
        body += "\npub fn special_handler() -> u64 { 42 }\n"
    if i % 2 == 0:
        body += f"// def fake_{i}(x):  # python-like example\n"
    with open(os.path.join(d, f"f{i:05d}.rs"), "w") as fh:
        fh.write(body)
os.makedirs(os.path.join(root, "gen_ignored"), exist_ok=True)
with open(os.path.join(root, "gen_ignored", "skip.rs"), "w") as fh:
    fh.write("// ZQX_NEEDLE_SYMBOL ignored\n")
print(f"corpus: {n} files in {root}")
