#!/usr/bin/env python3
"""Phase 1 deterministic audit for ADR-0008 §5 linked repositories ($0, no LLM).

Measures three things on pinned real open-source repository pairs:
1. Contract coverage: does `spoor def` recognize each upstream contract symbol?
   And how many real non-def contracts (HTTP routes, JSON wire fields, ini keys)
   exist that `spoor def` does not capture?
2. Self-definition filter: ADR-0008 §5 leaves out names the linked repository
   defines itself. On polyglot mirrored types (Go/Rust -> TS SDK), how many true
   cross-repo contracts does that rule suppress?
3. Noise / false positives: on a deterministic sample of up to 100 unrelated
   upstream definitions per ecosystem pair, how often does a linked repository
   contain spurious mentions (raw vs minus COMMON_MEMBERS vs ADR-0008 §5)?

Usage:
  python3 bench/linked_check.py --spoor ./spoor [--cache DIR] [--json OUT]
"""
import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import leftovers as L  # noqa: E402

# Exact 88 names from src/graph/gone.blood::COMMON_MEMBERS.
COMMON_MEMBERS = frozenset({
    "add", "all", "any", "append", "apply", "bind", "call", "catch", "clear", "clone", "close", "constructor", "contains", "copy",
    "count", "data", "date", "decode", "delete", "encode", "end", "entries", "equals", "error", "exec", "extend",
    "filter", "find", "first", "foreach", "format", "get", "group", "has", "hash", "id", "index", "info", "init", "insert",
    "items", "iter", "join", "key", "keys", "last", "len", "length", "load", "log", "lower", "map", "match", "max", "min",
    "name", "new", "next", "open", "parse", "pop", "print", "push", "put", "read", "remove", "replace", "reverse",
    "run", "search", "send", "set", "size", "sort", "split", "start", "stop", "strip", "sum", "test", "then",
    "tostring", "trim", "type", "update", "upper", "value", "values",
})

WORD_TOK = re.compile(r"[A-Za-z0-9_]+")

DEF_PATTERNS = {
    "py": ((".py",), re.compile(r"^\s*(?:async\s+)?(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]{3,})\b", re.M)),
    "go": ((".go",), re.compile(r"^(?:func\s+(?:\([^)]+\)\s*)?|type\s+|const\s+|var\s+)([A-Z][A-Za-z0-9_]{3,})\b", re.M)),
    "rs": ((".rs",), re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:fn|struct|enum|const|trait)\s+([A-Za-z_][A-Za-z0-9_]{3,})\b", re.M)),
}


def load_linked():
    with open(os.path.join(HERE, "linked_tasks.json"), encoding="utf-8") as fh:
        return json.load(fh)


def spoor_env(base):
    rt = os.path.join(base, "rt")
    cache = os.path.join(base, "cache")
    os.makedirs(rt, mode=0o700, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    return {**os.environ, "SPOOR_RUNTIME_DIR": rt, "SPOOR_CACHE_DIR": cache}


def spoor_index(spoor_bin, root, env):
    res = subprocess.run([spoor_bin, "index", root], env=env, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"spoor index failed on {root} (rc={res.returncode}): {res.stderr.strip() or res.stdout.strip()}")


def spoor_def(spoor_bin, name, root, env):
    res = subprocess.run([spoor_bin, "def", name, root, "--json"], env=env, capture_output=True, text=True)
    if res.returncode not in (0, 1):
        raise RuntimeError(f"spoor def {name!r} failed on {root} (rc={res.returncode}): {res.stderr.strip() or res.stdout.strip()}")
    try:
        data = json.loads(res.stdout)
    except ValueError as exc:
        raise RuntimeError(f"spoor def {name!r} on {root} returned invalid JSON (rc={res.returncode}): {exc}\nstdout={res.stdout[:300]!r}\nstderr={res.stderr[:300]!r}") from exc
    return int(data.get("total_definitions") or 0), [f.get("path", "") for f in data.get("files", [])]


def non_history_files(files):
    return {p: t for p, t in files.items() if not L.is_history(p)}


def build_word_index(files):
    idx = collections.defaultdict(set)
    for path, text in files.items():
        if L.is_history(path):
            continue
        for tok in set(WORD_TOK.findall(text)):
            idx[tok].add(path)
    return idx


def count_token_hits(files, token):
    """Whole-word match for identifier-like tokens; literal substring for routes."""
    use_word = bool(re.fullmatch(r"[A-Za-z0-9_]+", token))
    rx = L.word_re([token]) if use_word else re.compile(re.escape(token))
    hit_files = []
    hit_lines = 0
    for path, text in files.items():
        if L.is_history(path) or token not in text:
            continue
        matches = list(rx.finditer(text))
        if matches:
            hit_files.append(path)
            hit_lines += len(matches)
    return sorted(hit_files), hit_lines


def is_test_path(path):
    parts = path.lower().split("/")
    base = parts[-1]
    if any(seg in ("tests", "test", "testing", "fixtures") for seg in parts[:-1]):
        return True
    return base.startswith("test_") or base.endswith(("_test.go", "_test.py", "_test.rs", ".test.ts", ".spec.ts"))


def extract_upstream_defs(files, lang, src_prefix, exclude, limit=100):
    exts, rx = DEF_PATTERNS[lang]
    names = set()
    for path, text in files.items():
        if src_prefix and not path.startswith(src_prefix):
            continue
        if not path.endswith(exts) or is_test_path(path) or L.is_history(path):
            continue
        for m in rx.finditer(text):
            name = m.group(1)
            if name in exclude or name.startswith("_"):
                continue
            names.add(name)
    ordered = sorted(names)
    if len(ordered) <= limit:
        return ordered
    # Deterministic evenly spaced sample across sorted identifiers.
    step = len(ordered) / limit
    return [ordered[int(i * step)] for i in range(limit)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spoor", default="./spoor", help="path to spoor binary (default ./spoor)")
    cache_default = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "spoor-bench")
    ap.add_argument("--cache", default=cache_default, help=f"corpus cache directory (default {cache_default})")
    ap.add_argument("--noise-sample", type=int, default=100, help="upstream defs sampled per family (default 100)")
    ap.add_argument("--json", default=None, help="optional path to write structured JSON results")
    args = ap.parse_args()

    spoor_bin = os.path.abspath(shutil.which(args.spoor) or args.spoor)
    if not os.path.isfile(spoor_bin):
        sys.exit(f"spoor binary not found: {args.spoor}")

    data = load_linked()
    corpora = data["corpora"]
    tasks = data["tasks"]
    probes = data["non_def_probes"]
    noise_families = data["noise_families"]

    roots = {}
    trees = {}
    word_idx = {}
    print(f"Loading {len(corpora)} pinned corpora from {args.cache}...")
    for name, meta in corpora.items():
        root = L.fetch(name, meta, args.cache)
        roots[name] = root
        trees[name] = L.read_tree(root)
        word_idx[name] = build_word_index(trees[name])

    tmp = tempfile.mkdtemp(prefix="sp-lnk-")
    env = spoor_env(tmp)
    try:
        print(f"Indexing {len(corpora)} corpora with {spoor_bin} (isolated runtime {tmp})...")
        for name in corpora:
            spoor_index(spoor_bin, roots[name], env)

        # ---- 1. Contract tasks & self-def filter ----
        print("\n=== 1. Contract Coverage & ADR-0008 §5 Self-Def Filter (20 tasks) ===")
        print(f"{'task':32} {'family':23} {'up_def':>6} {'raw_f':>5} {'raw_l':>5} {'self_def_drop':>13} {'kept_f':>6}")
        task_rows = []
        by_family = collections.defaultdict(lambda: {"tasks": 0, "up_def": 0, "raw_files": 0, "kept_files": 0, "raw_lines": 0, "kept_lines": 0, "suppressed_repos": 0})
        for t in tasks:
            sym = t["old"][0]
            up_def_n, _ = spoor_def(spoor_bin, sym, roots[t["upstream"]], env)
            raw_files = 0
            raw_lines = 0
            kept_files = 0
            kept_lines = 0
            suppressed = []
            per_repo = {}
            for sib in t["linked"]:
                hfiles, hlines = count_token_hits(trees[sib], sym)
                sib_def_n, sib_def_files = spoor_def(spoor_bin, sym, roots[sib], env)
                raw_files += len(hfiles)
                raw_lines += hlines
                dropped = sib_def_n > 0 and len(hfiles) > 0
                if dropped:
                    suppressed.append(f"{sib}({sib_def_n})")
                else:
                    kept_files += len(hfiles)
                    kept_lines += hlines
                per_repo[sib] = {"raw_files": len(hfiles), "raw_lines": hlines, "self_defs": sib_def_n, "self_def_files": sib_def_files[:3], "dropped": dropped}
            fam = by_family[t["family"]]
            fam["tasks"] += 1
            fam["up_def"] += int(up_def_n > 0)
            fam["raw_files"] += raw_files
            fam["kept_files"] += kept_files
            fam["raw_lines"] += raw_lines
            fam["kept_lines"] += kept_lines
            fam["suppressed_repos"] += len(suppressed)
            sup_str = ",".join(suppressed) if suppressed else "-"
            print(f"{t['id']:32} {t['family']:23} {up_def_n:6d} {raw_files:5d} {raw_lines:5d} {sup_str:>13} {kept_files:6d}")
            task_rows.append({
                "id": t["id"], "family": t["family"], "symbol": sym,
                "upstream_defs": up_def_n, "raw_files": raw_files, "raw_lines": raw_lines,
                "kept_files": kept_files, "kept_lines": kept_lines,
                "suppressed": suppressed, "per_repo": per_repo,
            })

        print("\nGrouped by family:")
        for fam_name in ("same-lang-import", "polyglot-env-config", "polyglot-mirrored-type"):
            f = by_family[fam_name]
            if not f["tasks"]:
                continue
            pct = (f["kept_files"] / f["raw_files"] * 100) if f["raw_files"] else 0.0
            print(f"  {fam_name:24} tasks={f['tasks']:2d}  up_def={f['up_def']}/{f['tasks']}  raw_files={f['raw_files']:3d}  kept_files={f['kept_files']:3d} ({pct:5.1f}% kept)  suppressed_repo_links={f['suppressed_repos']}")

        # ---- 2. Non-def probes ----
        print("\n=== 2. Non-Definition Wire/CLI/Config Contract Probes (6 probes) ===")
        print(f"{'probe':28} {'kind':12} {'token':22} {'up_def':>6} {'up_f':>5} {'lnk_f':>5} {'lnk_l':>5}")
        probe_rows = []
        for p in probes:
            tok = p["token"]
            if re.fullmatch(r"[A-Za-z0-9_]+", tok):
                up_def_n, _ = spoor_def(spoor_bin, tok, roots[p["upstream"]], env)
            else:
                up_def_n = 0
            up_files, _ = count_token_hits(trees[p["upstream"]], tok)
            lnk_files = 0
            lnk_lines = 0
            for sib in p["linked"]:
                hf, hl = count_token_hits(trees[sib], tok)
                lnk_files += len(hf)
                lnk_lines += hl
            print(f"{p['id']:28} {p['kind']:12} {tok:22} {up_def_n:6d} {len(up_files):5d} {lnk_files:5d} {lnk_lines:5d}")
            probe_rows.append({
                "id": p["id"], "kind": p["kind"], "token": tok,
                "upstream_defs": up_def_n, "upstream_files": len(up_files),
                "linked_files": lnk_files, "linked_lines": lnk_lines,
            })

        # ---- 3. Noise / false-positive audit ----
        print(f"\n=== 3. Noise / False-Positive Audit (up to {args.noise_sample} unrelated upstream defs/family) ===")
        print(f"{'family':14} {'sampled':>7} {'raw_hit':>8} {'-common':>8} {'adr5_hit':>9} {'adr5_pct':>9}  examples")
        task_syms = {t["old"][0] for t in tasks}
        noise_rows = []
        def_cache = {}

        def cached_def(sym, repo_name):
            key = (repo_name, sym)
            if key not in def_cache:
                def_cache[key] = spoor_def(spoor_bin, sym, roots[repo_name], env)[0]
            return def_cache[key]

        for fam in noise_families:
            sample = extract_upstream_defs(trees[fam["upstream"]], fam["lang"], fam["src_prefix"], task_syms, limit=args.noise_sample)
            raw_hits = 0
            common_hits = 0
            adr5_hits = 0
            examples = []
            details = []
            for sym in sample:
                hit_repos = [sib for sib in fam["linked"] if sym in word_idx[sib]]
                if not hit_repos:
                    continue
                raw_hits += 1
                if sym.lower() in COMMON_MEMBERS:
                    continue
                common_hits += 1
                surviving = []
                for sib in hit_repos:
                    if cached_def(sym, sib) == 0:
                        surviving.append((sib, len(word_idx[sib][sym])))
                if surviving:
                    adr5_hits += 1
                    examples.append(f"{sym}({','.join(f'{s}:{c}' for s, c in surviving)})")
                    details.append({"symbol": sym, "surviving": [{"repo": s, "files": c} for s, c in surviving]})
            pct = (adr5_hits / len(sample) * 100) if sample else 0.0
            print(f"{fam['name']:14} {len(sample):7d} {raw_hits:8d} {common_hits:8d} {adr5_hits:9d} {pct:8.1f}%  {', '.join(examples[:6])}")
            noise_rows.append({
                "family": fam["name"], "sampled": len(sample),
                "raw_hits": raw_hits, "after_common": common_hits,
                "after_adr5": adr5_hits, "adr5_pct": round(pct, 2),
                "examples": details[:15],
            })

        # ---- 4. Verdict summary ----
        tot_raw = sum(r["raw_files"] for r in task_rows)
        tot_kept = sum(r["kept_files"] for r in task_rows)
        tot_updef = sum(1 for r in task_rows if r["upstream_defs"] > 0)
        tot_sup_tasks = sum(1 for r in task_rows if r["suppressed"])
        tot_sample = sum(r["sampled"] for r in noise_rows)
        tot_raw_noise = sum(r["raw_hits"] for r in noise_rows)
        tot_common_noise = sum(r["after_common"] for r in noise_rows)
        tot_adr5_noise = sum(r["after_adr5"] for r in noise_rows)
        probes_missed_by_def = sum(1 for p in probe_rows if p["upstream_defs"] == 0)
        print("\n=== Summary ===")
        print(f"  Upstream defs recognized by spoor def: {tot_updef}/{len(task_rows)}")
        print(f"  True contract files kept by ADR-0008 §5 self-def filter: {tot_kept}/{tot_raw} ({(tot_kept / tot_raw * 100) if tot_raw else 0:.1f}%) across {len(task_rows)} tasks ({tot_sup_tasks} tasks lost >= 1 sibling repo)")
        print(f"  Non-def probes invisible to spoor def (0 upstream defs): {probes_missed_by_def}/{len(probe_rows)}")
        print(f"  Unrelated upstream defs triggering linked mentions: raw {tot_raw_noise}/{tot_sample} ({tot_raw_noise/tot_sample*100:.1f}%), -COMMON_MEMBERS {tot_common_noise}/{tot_sample} ({tot_common_noise/tot_sample*100:.1f}%), ADR-0008 §5 {tot_adr5_noise}/{tot_sample} ({tot_adr5_noise/tot_sample*100:.1f}%)")

        if args.json:
            with open(args.json, "w", encoding="utf-8") as fh:
                json.dump({"tasks": task_rows, "probes": probe_rows, "noise": noise_rows}, fh, indent=2)
            print(f"  Wrote JSON report -> {args.json}")
    finally:
        subprocess.run([spoor_bin, "daemon", "stop"], env=env, capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
