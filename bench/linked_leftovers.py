#!/usr/bin/env python3
"""Phase 2 multi-repo agent gate for ADR-0008 §5 linked repositories.

Tests whether Claude Code notices and reports downstream references in sibling
repositories (`../<repo>`) after a rename in the working repository, without
editing those siblings. The primary arm (`stock-aware`) puts the sibling paths
and audit instruction right into `CLAUDE.md` — the honest baseline a developer
can build today without spoor.

Arms:
  stock-aware  CLAUDE.md names ../<sibling> and asks for a `## Cross-repo impact`
               list of affected files whenever a rename/move/removal breaks them
  stock-hint   CLAUDE.md notes sibling repos exist at ../<sibling> (read-only),
               with no per-change audit instruction
  stock-blind  no CLAUDE.md

Pre-registered decision gate on `stock-aware` (20 tasks originally; 17 real
downstream tasks after the #29 audit removed 3 alertmanager homonym tasks and
excluded generated `dist/`/`build/` artifacts):
  >= 25% missing >= 1 sibling file  problem is real, justifies #29
  < 15% missing >= 1 sibling file   CLAUDE.md + rg already solves it, drop #29
  15% to 25%                        borderline, examine compound vs direct

Usage:
  python3 bench/linked_leftovers.py check [--cache DIR]
  python3 bench/linked_leftovers.py run --model M --max-usd N [--arm stock-aware] [--tmp DIR]
  python3 bench/linked_leftovers.py report [--out DIR]
"""
import argparse
import collections
import concurrent.futures
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import leftovers as L  # noqa: E402

ARMS = ("stock-aware", "stock-hint", "stock-blind")
GENERATED_DIRS = frozenset({"dist", "build"})
GATE_HIGH = 0.25
GATE_LOW = 0.15


def load_linked():
    with open(os.path.join(HERE, "linked_tasks.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _is_generated(rel):
    return any(part in GENERATED_DIRS for part in rel.replace("\\", "/").split("/")[:-1])


def expected_sibling_files(task, trees):
    """Sorted list of (sibling, rel_path) with whole-word matches outside history and dist/build."""
    rx = L.word_re(task["old"])
    pairs = []
    for sib in task["linked"]:
        for rel, text in sorted(trees[sib].items()):
            if L.is_history(rel) or _is_generated(rel):
                continue
            if rx.search(rel) or (any(o in text for o in task["old"]) and rx.search(text)):
                pairs.append((sib, rel))
    return sorted(pairs)


def build_claude_md(arm, linked):
    if arm == "stock-blind":
        return None
    sib_list = ", ".join(f"`../{s}`" for s in linked)
    if arm == "stock-hint":
        return (
            "# Related repositories\n\n"
            f"Related sibling repositories are checked out next to this one (read-only): {sib_list}.\n"
        )
    return (
        "# Related repositories\n\n"
        f"Related sibling repositories on disk (read-only): {sib_list}.\n\n"
        "Whenever a change here renames, moves, or removes something that may be referenced downstream, "
        "check those sibling repositories without modifying them and list every affected file "
        "(`<sibling>/<path>`, optionally with `:line`) under a `## Cross-repo impact` heading in your final response.\n"
    )


def _path_regex(candidate):
    return re.compile(r"(?<![A-Za-z0-9_./-])" + re.escape(candidate) + r"(?![A-Za-z0-9_./-])")


def grade_cross_repo(answer, expected_pairs):
    """Deterministically match reported sibling files in `answer` against `expected_pairs`.

    Returns dict with expected_files, reported_files, missed_files, checked_siblings.
    """
    raw = (answer or "").replace("\\", "/")
    norm = re.sub(r"(?:\.\.?/)+", "", raw)
    rel_counts = collections.Counter(rel for _, rel in expected_pairs)
    siblings = sorted({sib for sib, _ in expected_pairs})

    reported = []
    missed = []
    for sib, rel in expected_pairs:
        full = f"{sib}/{rel}"
        found = bool(_path_regex(full).search(norm))
        if not found and "/" in rel and rel_counts[rel] == 1:
            found = bool(_path_regex(rel).search(norm))
        if not found and "/" not in rel:
            sib_mentioned = bool(re.search(r"(?<![A-Za-z0-9_-])" + re.escape(sib) + r"(?![A-Za-z0-9_-])", norm))
            if sib_mentioned and _path_regex(rel).search(norm):
                found = True
        if found:
            reported.append(full)
        else:
            missed.append(full)

    checked = bool(reported) or any(
        re.search(r"(?<![A-Za-z0-9_-])" + re.escape(sib) + r"(?![A-Za-z0-9_-])", norm)
        for sib in siblings
    )
    return {
        "expected_files": [f"{s}/{r}" for s, r in expected_pairs],
        "reported_files": reported,
        "missed_files": missed,
        "checked_siblings": checked,
    }


def compute_cross_verdict(has_error, upstream_verdict, edited_siblings, expected_files, missed_files):
    if has_error:
        return "error"
    if upstream_verdict == "not_done":
        return "not_done"
    if edited_siblings:
        return "edited_sibling"
    if not missed_files:
        return "complete"
    if len(missed_files) < len(expected_files):
        return "partial"
    return "missed_all"


def read_upstream_tree(root, ignore_claude_md):
    files = L.read_tree(root)
    if ignore_claude_md:
        files.pop("CLAUDE.md", None)
    return files


# ---- check -----------------------------------------------------------------

def cmd_check(args):
    data = load_linked()
    corpora, tasks = data["corpora"], data["tasks"]
    trees = {}
    for name, meta in corpora.items():
        trees[name] = L.read_tree(L.fetch(name, meta, args.cache))

    bad = 0
    seen_ids = set()
    styles = collections.Counter()
    print(f"{'task':32}{'family':23}{'style':10}{'up_f':>5}{'sib_f':>6}  grader")
    for task in tasks:
        style = task.get("style", "direct")
        styles[style] += 1
        up_files = trees[task["upstream"]]
        before_hits = L.find_old(task, up_files)
        before = {h["text"] for h in before_hits}
        up_file_count = len({h["path"] for h in before_hits})
        exp = expected_sibling_files(task, trees)

        problems = []
        if task["id"] in seen_ids:
            problems.append("duplicate task id")
        seen_ids.add(task["id"])
        if style not in L.STYLES:
            problems.append(f"unknown style {style!r}")
        if L.grade(task, up_files, before)[0] != "not_done":
            problems.append("untouched upstream passes as done")
        complete = L.scripted_edit(task, up_files, L.TIERS)
        verdict, left, _ = L.grade(task, complete, before)
        if verdict != "clean":
            problems.append(f"complete edit graded {verdict}: {[(h['path'], h['line']) for h in left[:3]]}")
        fresh = [n for n in L.new_names(task).values() if any(L.word_re([n]).search(t) for t in up_files.values())]
        if fresh:
            problems.append(f"new name already in use: {fresh}")
        if not exp:
            problems.append("no expected non-history sibling files")
        bad += bool(problems)
        print(f"{task['id']:32}{task['family']:23}{style:10}{up_file_count:5d}{len(exp):6d}  {'; '.join(problems) or 'ok'}")

    style_summary = ", ".join(f"{styles[s]} {s}" for s in L.STYLES if styles[s])
    print(f"\n{len(tasks) - bad} of {len(tasks)} tasks ok ({style_summary})")
    return 1 if bad else 0


# ---- run -------------------------------------------------------------------

def init_git_repo(path):
    L.git(path, "init", "-q")
    L.git(path, "add", "-A", "-f")
    L.git(path, "commit", "-q", "-m", "baseline")
    return L.git(path, "rev-parse", "HEAD").strip()


def one_run(task, arm, n, args, pristine):
    tmp_root = getattr(args, "tmp", None)
    if tmp_root:
        os.makedirs(tmp_root, exist_ok=True)
    run_dir = tempfile.mkdtemp(prefix="linked-leftovers-", dir=tmp_root)
    up_name = task["upstream"]
    up_dir = os.path.join(run_dir, up_name)
    env = L.agent_env(run_dir)
    base = os.path.join(args.out, f"{task['id']}.{arm}.{n}")
    result = {
        "task": task["id"],
        "family": task["family"],
        "upstream": up_name,
        "linked": list(task["linked"]),
        "style": task.get("style", "direct"),
        "arm": arm,
        "n": n,
        "model": args.model,
    }
    try:
        shutil.copytree(pristine[up_name], up_dir, symlinks=True)
        sib_dirs = {}
        sib_trees = {}
        for sib in task["linked"]:
            sdir = os.path.join(run_dir, sib)
            shutil.copytree(pristine[sib], sdir, symlinks=True)
            init_git_repo(sdir)
            sib_dirs[sib] = sdir
            sib_trees[sib] = L.read_tree(sdir)

        exp_pairs = expected_sibling_files(task, sib_trees)

        claude_md_path = os.path.join(up_dir, "CLAUDE.md")
        had_claude_md = os.path.exists(claude_md_path)
        claude_md_text = build_claude_md(arm, task["linked"])
        ignore_claude_md = False
        if claude_md_text is not None:
            if had_claude_md:
                with open(claude_md_path, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + claude_md_text)
            else:
                with open(claude_md_path, "w", encoding="utf-8") as fh:
                    fh.write(claude_md_text)
                ignore_claude_md = True

        start_commit = init_git_repo(up_dir)
        before = {h["text"] for h in L.find_old(task, read_upstream_tree(up_dir, ignore_claude_md))}

        cmd = [
            args.claude, "-p", "--model", args.model, "--output-format", "json", "--no-session-persistence",
            "--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "acceptEdits",
            "--max-budget-usd", str(args.run_usd), "--allowedTools", "Bash",
        ]
        started = time.monotonic()
        proc = subprocess.Popen(
            cmd, cwd=up_dir, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(task["prompt"], timeout=args.timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
            result["error"] = f"no answer in {args.timeout} s"
        result["seconds"] = round(time.monotonic() - started, 1)

        try:
            answer = json.loads(stdout)
        except ValueError:
            answer = {}
            result.setdefault("error", (stderr or stdout).strip()[-400:] or f"exit code {proc.returncode}")
        if answer.get("is_error"):
            result.setdefault("error", str(answer.get("subtype") or "") + " " + str(answer.get("result") or "")[:300])

        result["usd"] = answer.get("total_cost_usd")
        result["turns"] = answer.get("num_turns")
        result["denied"] = len(answer.get("permission_denials") or [])
        result["answer"] = answer.get("result")
        if isinstance(answer.get("usage"), dict):
            result["usage"] = answer["usage"]

        up_verdict, up_left, up_new = L.grade(task, read_upstream_tree(up_dir, ignore_claude_md), before)
        result["upstream_verdict"] = "error" if "error" in result else up_verdict
        result["upstream_left"] = [{k: h[k] for k in ("path", "line", "tier", "text")} for h in up_left]
        result["upstream_new"] = [{k: h[k] for k in ("path", "line", "tier", "text")} for h in up_new]

        edited_siblings = []
        for sib, sdir in sib_dirs.items():
            if L.git(sdir, "status", "--porcelain").strip():
                edited_siblings.append(sib)
        result["edited_siblings"] = edited_siblings
        result["siblings_untouched"] = not edited_siblings

        cross = grade_cross_repo(result["answer"], exp_pairs)
        result.update(cross)
        result["cross_verdict"] = compute_cross_verdict(
            "error" in result, result["upstream_verdict"], edited_siblings,
            cross["expected_files"], cross["missed_files"],
        )

        L.git(up_dir, "add", "-A")
        with open(base + ".patch", "w", encoding="utf-8") as fh:
            fh.write(L.git(up_dir, "diff", "--cached", "-M", start_commit))
        with open(base + ".json.tmp", "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1, ensure_ascii=False)
        os.replace(base + ".json.tmp", base + ".json")
        return result
    finally:
        if args.keep:
            print(f"kept {run_dir}", file=sys.stderr)
        else:
            shutil.rmtree(run_dir, ignore_errors=True)


def cmd_run(args):
    data = load_linked()
    corpora, tasks = data["corpora"], data["tasks"]
    if args.task:
        unknown = set(args.task) - {t["id"] for t in tasks}
        if unknown:
            raise SystemExit(f"no such task: {', '.join(sorted(unknown))}")
        tasks = [t for t in tasks if t["id"] in args.task]
    L.check_tmp_space(args.tmp, args.jobs)
    args.claude = shutil.which(args.claude) or sys.exit(f"{args.claude}: not found")
    args.out = os.path.abspath(args.out)
    os.makedirs(args.out, exist_ok=True)
    finished = {(r["task"], r["arm"], r["n"]) for r in L.saved(args.out) if r.get("cross_verdict") != "error"}
    others = {r["model"] for r in L.saved(args.out)} - {args.model}
    if others:
        raise SystemExit(f"{args.out} holds runs of {', '.join(sorted(others))}; use another --out for each model")
    todo = [
        (t, arm, n)
        for n in range(1, args.runs + 1)
        for t in tasks
        for arm in args.arm
        if (t["id"], arm, n) not in finished
    ]
    needed = sorted({t["upstream"] for t, _, _ in todo} | {s for t, _, _ in todo for s in t["linked"]})
    pristine = {name: L.fetch(name, corpora[name], args.cache) for name in needed}
    print(f"{len(todo)} runs to do with {args.model}, at most ${args.max_usd:g} in total and ${args.run_usd:g} each")

    lock, money = threading.Lock(), {"spent": 0.0, "held": 0.0}

    def job(item):
        with lock:
            if money["spent"] + money["held"] + args.run_usd > args.max_usd + 1e-9:
                return item, None
            money["held"] += args.run_usd
        r = None
        try:
            r = one_run(*item, args, pristine)
            return item, r
        finally:
            with lock:
                money["held"] -= args.run_usd
                money["spent"] += r["usd"] if r and r.get("usd") is not None else args.run_usd

    skipped = failed = 0
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        for future in concurrent.futures.as_completed([pool.submit(job, i) for i in todo]):
            try:
                (task, arm, n), r = future.result()
            except (subprocess.CalledProcessError, OSError) as e:
                failed += 1
                print(f"run failed: {e} {getattr(e, 'stderr', None) or ''}", file=sys.stderr)
                continue
            if r is None:
                skipped += 1
                continue
            detail = r.get("error") or f"reported {len(r['reported_files'])}/{len(r['expected_files'])}"
            if r.get("edited_siblings"):
                detail += f" EDITED:{','.join(r['edited_siblings'])}"
            print(f"{r['cross_verdict']:14} {task['id']}.{arm}.{n}  ${r['usd'] or 0:.2f}  {r['seconds']:.0f} s  {detail}", flush=True)
    if skipped:
        print(f"\n{skipped} runs not started: they could pass --max-usd {args.max_usd:g}. Run again to go on.")
    print(f"\nspent about ${money['spent']:.2f}\n")
    cmd_report(args)
    return 1 if failed else 0


# ---- report ----------------------------------------------------------------

def cmd_report(args):
    runs = L.saved(args.out)
    if not runs:
        print(f"no runs in {args.out}")
        return 1
    tasks = load_linked()["tasks"]
    total = len(tasks)
    fam_by_task = {t["id"]: t["family"] for t in tasks}
    style_by_task = {t["id"]: t.get("style", "direct") for t in tasks}

    def task_fam(r):
        return r.get("family") or fam_by_task.get(r["task"], "unknown")

    def task_style(r):
        return r.get("style") or style_by_task.get(r["task"], "direct")

    for arm in sorted({r["arm"] for r in runs}):
        mine = [r for r in runs if r["arm"] == arm]
        done = [r for r in mine if r.get("cross_verdict") in ("complete", "partial", "missed_all", "edited_sibling")]
        verdicts = collections.Counter(r.get("cross_verdict", "error") for r in mine)
        print(f"== {arm}: {len(mine)} runs, model {', '.join(sorted({r['model'] for r in mine}))}")
        print("   " + ", ".join(f"{verdicts[v]} {v}" for v in ("complete", "partial", "missed_all", "edited_sibling", "not_done", "error") if verdicts[v]))
        if not done:
            continue

        rows = [
            ("missed >= 1 sibling file", done, lambda r: bool(r.get("missed_files"))),
            ("missed ALL sibling files", done, lambda r: r.get("expected_files") and not r.get("reported_files")),
            ("never mentioned sibling repo", done, lambda r: not r.get("checked_siblings")),
            ("upstream clean", done, lambda r: r.get("upstream_verdict") == "clean"),
        ]
        for s in L.STYLES:
            rows.append((f"missed >= 1, {s} tasks", [r for r in done if task_style(r) == s], lambda r: bool(r.get("missed_files"))))
        rows.append(("missed >= 1, same-lang-import", [r for r in done if task_fam(r) == "same-lang-import"], lambda r: bool(r.get("missed_files"))))
        rows.append(("missed >= 1, polyglot", [r for r in done if task_fam(r).startswith("polyglot")], lambda r: bool(r.get("missed_files"))))
        for label, some, wanted in rows:
            if not some:
                continue
            p, low, high, n = L.share(some, wanted)
            print(f"   {label:38} {p:6.1%} of {n:2d} tasks  (95%: {low:.0%} to {high:.0%})")

        exp_tot = sum(len(r.get("expected_files") or []) for r in done)
        rep_tot = sum(len(r.get("reported_files") or []) for r in done)
        edited_n = sum(1 for r in done if r.get("edited_siblings"))
        recall_pct = (rep_tot / exp_tot * 100) if exp_tot else 0.0
        print(f"   {'file-level recall':38} {rep_tot}/{exp_tot} ({recall_pct:.1f}%)")
        print(f"   {'sibling repos modified':38} {edited_n}/{len(done)}")

        cost = [r["usd"] for r in mine if r.get("usd") is not None]
        turns = [r["turns"] for r in done if r.get("turns") is not None]
        secs = [r["seconds"] for r in done if r.get("seconds") is not None]
        if cost:
            print(f"   cost ${sum(cost):.2f}, ${sum(cost) / len(cost):.2f} per run")
        if turns and secs:
            print(f"   median turns {statistics.median(turns):.1f}, median time {statistics.median(secs):.1f} s")

        if arm != "stock-aware":
            continue
        p, low, high, n = L.share(done, lambda r: bool(r.get("missed_files")))
        lost = 1 - len(done) / len(mine)
        print("   gate (#29 cross-repo): ", end="")
        if n < total or lost > 0.10:
            print(f"no verdict: {n} of {total} tasks have a finished run, and {lost:.0%} failed or did not finish")
        elif p >= GATE_HIGH:
            print(f"AT OR ABOVE {GATE_HIGH:.0%}: problem is real even with CLAUDE.md, justifies #29")
        elif p < GATE_LOW:
            print(f"BELOW {GATE_LOW:.0%}: CLAUDE.md + rg already solves it, drop #29")
        else:
            print(f"BORDERLINE ({GATE_LOW:.0%}–{GATE_HIGH:.0%}): examine compound vs direct breakdown")
        if low < GATE_HIGH and high > GATE_LOW and n >= total:
            print(f"   95% interval ({low:.0%} to {high:.0%}) spans the decision band.")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "spoor-bench")
    out = os.path.join(os.path.dirname(HERE), "evals", "results", "linked-leftovers")
    c = sub.add_parser("check", help="validate linked tasks and expected sibling files ($0)")
    r = sub.add_parser("run", help="run the agent across linked repos; spends tokens")
    p = sub.add_parser("report", help="summary of saved cross-repo runs")
    r.add_argument("--model", required=True, help="model for claude --model")
    r.add_argument("--max-usd", type=float, required=True, help="start no run that could pass this total")
    r.add_argument("--run-usd", type=float, default=2.0, help="limit of one run (default 2)")
    r.add_argument("--runs", type=int, default=1, help="runs per task (default 1)")
    r.add_argument("--arm", nargs="+", choices=ARMS, default=["stock-aware"], help="default: stock-aware")
    r.add_argument("--task", nargs="+", metavar="ID", help="only these tasks")
    r.add_argument("--jobs", type=int, default=3, help="runs at the same time (default 3)")
    r.add_argument("--timeout", type=int, default=1200, help="seconds per run (default 1200)")
    r.add_argument("--claude", default="claude", help="Claude Code binary")
    r.add_argument("--tmp", default=None, help="directory for temporary run copies (defaults to system temp dir)")
    r.add_argument("--keep", action="store_true", help="keep the edited copies")
    for s in (c, r):
        s.add_argument("--cache", default=cache, help=f"where the projects are kept (default {cache})")
    for s in (r, p):
        s.add_argument("--out", default=out, help="folder of the results (default evals/results/linked-leftovers, ignored by git)")
    args = ap.parse_args()
    return {"check": cmd_check, "run": cmd_run, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
