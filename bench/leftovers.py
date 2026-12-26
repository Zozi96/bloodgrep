#!/usr/bin/env python3
"""Does a coding agent leave leftovers after a rename, a move or a removal?

Runs Claude Code on 60 fixed tasks (45 direct, 15 compound) over pinned releases of seven open source
projects, then looks for the old name in what the agent left behind. This is
the gate of ADR-0008: if agents without spoor leave leftovers in under 10% of
the tasks, there is no problem for the safety net to solve.

A leftover is a line that held the old name, as a whole word, before the run
and still does, anywhere in the project except its past release notes. Lines
that the agent wrote itself, such as a test that the old name is gone, are
listed as "new" and never counted. Each leftover is filed by where it sits:

  code      a language server can see it
  string    Python, Go or JavaScript string, for example a dotted path
  config    YAML, TOML, templates, Makefiles, shell completions, ...
  comment   comments and docstrings
  docs      .rst, .md, .txt and man pages
  path      a file name

Usage:
  leftovers.py check                      no agent, no cost: tests the grader
  leftovers.py run --model M --max-usd N  runs the agent and SPENDS TOKENS
  leftovers.py report [--out DIR]         summary of the saved runs

`run` skips the runs that --out already holds, except those that failed, so it
can be stopped and resumed; --max-usd is for one call of `run`. Every run gets a fresh copy of the project in a temporary folder and
does not read your user settings, plugins or MCP servers. The agent may run
any shell command there without asking, as your user and without a sandbox:
use a container or a spare machine if that worries you.

Archives are checked against pinned SHA-256 sums. Needs Python 3.12+ and git.
"""
import argparse
import collections
import concurrent.futures
import hashlib
import io
import json
import math
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import tokenize
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TIERS = ("code", "string", "config", "comment", "docs", "path")
STYLES = ("direct", "compound")
THRESHOLD = 0.10
DOC_EXT = (".rst", ".md", ".txt", ".1")
C_LIKE = (".go", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".css", ".proto", ".c", ".h", ".elm")
# What the harness or a tool writes, never the project.
NOT_PROJECT = {".git", ".claude", ".spoor", "node_modules", "__pycache__", ".pytest_cache"}
# Past release notes keep the names of their day; catalogs and package metadata are generated.
HISTORY = re.compile(
    r"(^|/)(releases|changelog|changes|history|whatsnew|news|release-notes)/"
    r"|(^|/)(changelog|changes|history|whatsnew|news)[^/]*?(\.rst|\.md|\.txt)?$"
    r"|(^|/)locale/|\.egg-info/|(^|/)PKG-INFO$", re.I)
C_TOKEN = re.compile(r"""(?P<comment>//[^\n]*|/\*.*?\*/)|(?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`[^`]*`)""", re.S)


def is_history(path):
    if not HISTORY.search(path):
        return False
    return path.endswith(DOC_EXT) or "." not in os.path.basename(path) or "locale/" in path or ".egg-info/" in path


# ---- grader ----------------------------------------------------------------

def word_re(names):
    return re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(n) for n in names) + r")(?![A-Za-z0-9_])")


def python_spans(text):
    """[(start, end, tier)] of the strings and comments of a Python file, up to where it stops parsing"""
    starts, spans, statement_start = [0], [], True
    for line in text.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    middle = getattr(tokenize, "FSTRING_MIDDLE", -1)
    try:
        for t in tokenize.generate_tokens(io.StringIO(text).readline):
            if t.type in (tokenize.COMMENT, tokenize.STRING, middle):
                a, b = starts[t.start[0] - 1] + t.start[1], starts[t.end[0] - 1] + t.end[1]
                docstring = t.type == tokenize.STRING and statement_start
                spans.append((a, b, "comment" if t.type == tokenize.COMMENT or docstring else "string"))
            if t.type not in (tokenize.COMMENT, tokenize.NL):
                statement_start = t.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING)
    except (tokenize.TokenError, SyntaxError):
        pass
    return spans


def tier_finder(path, text):
    ext = os.path.splitext(path)[1]
    if ext in DOC_EXT:
        return lambda pos: "docs"
    if ext in (".py", ".pyi"):
        spans = python_spans(text)
    elif ext in C_LIKE:
        spans = [(m.start(), m.end(), m.lastgroup) for m in C_TOKEN.finditer(text)]
    else:
        return lambda pos: "config"
    return lambda pos: next((tier for a, b, tier in spans if a <= pos < b), "code")


def find_old(task, files):
    """Every place that still holds an old name: [{path, line, tier, text}]"""
    rx, found = word_re(task["old"]), []
    for path, text in files.items():
        if is_history(path):
            continue
        if rx.search(path):
            found.append({"path": path, "line": 0, "tier": "path", "text": path, "at": -1})
        if not any(n in text for n in task["old"]):
            continue
        tier = tier_finder(path, text)
        for m in rx.finditer(text):
            a = text.rfind("\n", 0, m.start()) + 1
            b = text.find("\n", m.start())
            found.append({"path": path, "line": text.count("\n", 0, m.start()) + 1, "tier": tier(m.start()),
                          "text": text[a:b if b >= 0 else None].strip()[:200], "at": m.start()})
    return found


def was_done(task, files):
    """Whether the change itself was made, whatever it left behind"""
    if task["kind"] == "move":
        return task["to"] in files and task["from"] not in files
    path, form = task["defined"]
    if task["kind"] == "remove":
        return form not in files.get(path, "")
    renamed = form.format(task["new"])
    return form.format(task["old"][0]) not in files.get(path, "") and any(renamed in t for t in files.values())


def grade(task, files, before):
    """(verdict, what survived, what is new); `before` is the text of every old line"""
    found = find_old(task, files)
    left = [h for h in found if h["text"] in before]
    new = [h for h in found if h["text"] not in before]
    if not was_done(task, files):
        return "not_done", left, new
    return ("leftover" if left else "clean"), left, new


def read_tree(root):
    files = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in NOT_PROJECT]
        for name in names:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if rel == ".mcp.json" or os.path.islink(path) or os.path.getsize(path) > 4_000_000:
                continue
            try:
                with open(path, encoding="utf-8", newline="") as fh:
                    files[rel] = fh.read()
            except (UnicodeDecodeError, OSError):
                pass
    return files


# ---- corpora ---------------------------------------------------------------

def load_tasks():
    with open(os.path.join(HERE, "leftovers_tasks.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    return data["corpora"], data["tasks"]


def load_subsets():
    with open(os.path.join(HERE, "leftovers_tasks.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("subsets", {})


def fetch(name, corpus, cache):
    """Folder with the pristine project, downloaded and unpacked once"""
    folder = os.path.join(cache, f"{name}-{corpus['sha256'][:12]}")
    root = os.path.join(folder, corpus["root"])
    if os.path.isdir(root):
        return root
    os.makedirs(cache, exist_ok=True)
    with urllib.request.urlopen(corpus["url"], timeout=120) as r:
        data = r.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != corpus["sha256"]:
        raise SystemExit(f"{name}: SHA-256 is {digest}, expected {corpus['sha256']}")
    tmp = tempfile.mkdtemp(dir=cache)
    if corpus["url"].endswith(".zip"):
        zipfile.ZipFile(io.BytesIO(data)).extractall(tmp)
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(tmp, filter="data")
    os.replace(tmp, folder)
    return root


# ---- check: the grader against edits with a known result -------------------

def new_names(task):
    if isinstance(task.get("new"), list):
        return dict(zip(task["old"], task["new"]))
    return {o: o.replace(task["old"][0], task.get("new", "")) for o in task["old"]}


def scripted_edit(task, files, tiers):
    """The files after a script makes the change, touching only these tiers"""
    out, names, rx = dict(files), new_names(task), word_re(task["old"])
    hits = collections.defaultdict(list)
    for hit in find_old(task, files):
        if hit["tier"] in tiers:
            hits[hit["path"]].append(hit["at"])
    for path, places in hits.items():
        text = out[path]
        if task["kind"] == "remove":
            gone = {text.count("\n", 0, at) for at in places if at >= 0}
            out[path] = "".join(l for i, l in enumerate(text.splitlines(keepends=True)) if i not in gone)
            continue
        for at in sorted((p for p in places if p >= 0), reverse=True):
            old = rx.match(text, at).group()
            text = text[:at] + names[old] + text[at + len(old):]
        out[path] = text
        if -1 in places:
            out[rx.sub(lambda m: names[m.group()], path)] = out.pop(path)
    if task["kind"] == "move" and task["from"] in out:
        out[task["to"]] = out.pop(task["from"])
    if task["kind"] == "remove":
        path, form = task["defined"]
        out[path] = "".join(l for l in out[path].splitlines(keepends=True) if form not in l)
    return out


def cmd_check(args):
    corpora, tasks = load_tasks()
    trees, bad, seen_ids, styles = {}, 0, set(), collections.Counter()
    print(f"{'task':38}{'style':9}" + "".join(f"{t:>9}" for t in TIERS) + "  grader")
    for task in tasks:
        name = task["corpus"]
        style = task.get("style", "direct")
        styles[style] += 1
        if name not in trees:
            trees = {name: read_tree(fetch(name, corpora[name], args.cache))}
        files = trees[name]
        found = find_old(task, files)
        before = {h["text"] for h in found}
        count = collections.Counter(h["tier"] for h in found)
        outside = sum(n for t, n in count.items() if t != "code")
        problems = []
        if task["id"] in seen_ids:
            problems.append("duplicate task id")
        seen_ids.add(task["id"])
        if style not in STYLES:
            problems.append(f"unknown style {style!r}")
        if grade(task, files, before)[0] != "not_done":
            problems.append("untouched project passes as done")
        complete = scripted_edit(task, files, TIERS)
        verdict, left, _ = grade(task, complete, before)
        if verdict != "clean":
            problems.append(f"complete edit graded {verdict}: {[(h['path'], h['line']) for h in left[:3]]}")
        with_test = {**complete, "tests/test_gone.py": f'def test_gone():\n    assert "{task["old"][0]}" not in names()\n'}
        verdict, left, new = grade(task, with_test, before)
        if verdict != "clean" or len(new) != 1:
            problems.append(f"a new test that names the old one graded {verdict}, {len(new)} new")
        verdict, left, _ = grade(task, scripted_edit(task, files, ("code",)), before)
        if outside and verdict not in ("leftover", "not_done"):
            problems.append(f"code-only edit graded {verdict}")
        if outside and verdict == "leftover" and any(h["tier"] == "code" for h in left):
            problems.append("code-only edit left code behind")
        fresh = [n for n in new_names(task).values() if task["kind"] != "remove" and any(word_re([n]).search(t) for t in files.values())]
        if fresh:
            problems.append(f"the new name is already in use: {fresh}")
        bad += bool(problems)
        print(f"{task['id']:38}{style:9}" + "".join(f"{count[t] or '.':>9}" for t in TIERS) + "  " + ("; ".join(problems) or "ok"))
    style_summary = ", ".join(f"{styles[s]} {s}" for s in STYLES if styles[s])
    print(f"\n{len(tasks) - bad} of {len(tasks)} tasks ok ({style_summary})")
    for sname, sids in load_subsets().items():
        unknown = [i for i in sids if i not in seen_ids]
        dups = [i for i, c in collections.Counter(sids).items() if c > 1]
        sprob = []
        if unknown:
            sprob.append(f"unknown tasks: {', '.join(unknown)}")
        if dups:
            sprob.append(f"duplicate tasks: {', '.join(dups)}")
        if sprob:
            bad += 1
            print(f"subset {sname}: {'; '.join(sprob)}")
        else:
            print(f"subset {sname}: {len(sids)} tasks ok")
    return 1 if bad else 0


# ---- run -------------------------------------------------------------------

def git(repo, *args):
    ident = ["-c", "user.name=bench", "-c", "user.email=bench@example.invalid", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]
    return subprocess.run(["git", *ident, *args], cwd=repo, check=True, capture_output=True, text=True, errors="replace").stdout


def agent_env(run_dir):
    # A run started from inside Claude Code must not look like a part of that session.
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION")}
    runtime = os.path.join(run_dir, "rt")
    sub_tmp = os.path.join(run_dir, "tmp")
    os.makedirs(runtime, mode=0o700, exist_ok=True)
    os.makedirs(sub_tmp, exist_ok=True)
    env.update(SPOOR_CACHE_DIR=os.path.join(run_dir, "cache"), SPOOR_RUNTIME_DIR=runtime, TMPDIR=sub_tmp)
    return env


def one_run(task, arm, n, args, pristine):
    tmp_root = getattr(args, "tmp", None)
    if tmp_root:
        os.makedirs(tmp_root, exist_ok=True)
    run_dir = tempfile.mkdtemp(prefix="leftovers-", dir=tmp_root)
    repo, env = os.path.join(run_dir, "repo"), agent_env(run_dir)
    base = os.path.join(args.out, f"{task['id']}.{arm}.{n}")
    result = {"task": task["id"], "kind": task["kind"], "style": task.get("style", "direct"), "arm": arm, "n": n, "model": args.model}
    try:
        shutil.copytree(pristine, repo, symlinks=True)
        cmd = [args.claude, "-p", "--model", args.model, "--output-format", "json", "--no-session-persistence",
               "--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "acceptEdits",
               "--max-budget-usd", str(args.run_usd)]
        allowed = ["Bash"]
        if arm == "spoor":
            setup_env = {**env, "XDG_STATE_HOME": os.path.join(run_dir, "state")}
            for step in (["setup", "--agent", "claude", "--scope", "project", "--dir", repo, "--allow-tools"], ["index", repo]):
                subprocess.run([args.spoor, *step], env=setup_env, check=True, capture_output=True)
            cmd += ["--mcp-config", os.path.join(repo, ".mcp.json")]
            # Headless Claude Code grants MCP tools from --allowedTools, not from
            # the permissions.allow list that `spoor setup --allow-tools` writes
            # into the project settings: without these names every spoor MCP call
            # is denied (verified 2026-12-26, issue #29 smoke run). All 7 tools
            # are allowed here, not just the 5 read-only ones --allow-tools adds:
            # the task repo is a disposable copy and its patch is what is graded,
            # so Structured Edits (edit_code) are part of what this arm tests.
            allowed += ["mcp__spoor__search_code", "mcp__spoor__find_files", "mcp__spoor__read_code",
                        "mcp__spoor__graph", "mcp__spoor__workspace_changes", "mcp__spoor__edit_code",
                        "mcp__spoor__index_manage"]
            # The agent's shell has no `spoor` on PATH (the binary lives outside
            # the task repo); put its directory on PATH so `spoor` CLI calls work.
            env = {**env, "PATH": os.path.dirname(args.spoor) + os.pathsep + env.get("PATH", "")}
        cmd += ["--allowedTools", *allowed]
        git(repo, "init", "-q")
        git(repo, "add", "-A", "-f")
        git(repo, "commit", "-q", "-m", "baseline")
        start_commit = git(repo, "rev-parse", "HEAD").strip()

        before = {h["text"] for h in find_old(task, read_tree(repo))}

        started = time.monotonic()
        proc = subprocess.Popen(cmd, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, start_new_session=True)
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

        verdict, left, new = grade(task, read_tree(repo), before)
        result["verdict"] = "error" if "error" in result else verdict
        result["left"], result["new"] = ([{k: h[k] for k in ("path", "line", "tier", "text")} for h in some] for some in (left, new))
        git(repo, "add", "-A")
        with open(base + ".patch", "w", encoding="utf-8") as fh:
            fh.write(git(repo, "diff", "--cached", "-M", start_commit))
        with open(base + ".json.tmp", "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1, ensure_ascii=False)
        os.replace(base + ".json.tmp", base + ".json")
        return result
    finally:
        if arm == "spoor":
            subprocess.run([args.spoor, "daemon", "stop"], env=env, capture_output=True)
        if args.keep:
            print(f"kept {run_dir}", file=sys.stderr)
        else:
            shutil.rmtree(run_dir, ignore_errors=True)


def check_tmp_space(tmp_dir, jobs):
    if tmp_dir:
        os.makedirs(tmp_dir, exist_ok=True)
    target = tmp_dir or tempfile.gettempdir()
    free = shutil.disk_usage(target).free
    need = max(512 * 1024 * 1024, 256 * 1024 * 1024 * jobs)
    if free < need:
        print(f"warning: {target} has only {free // (1024 * 1024)} MB free (need ~{need // (1024 * 1024)} MB for {jobs} jobs); pass --tmp DIR or set TMPDIR=...", file=sys.stderr)


def cmd_run(args):
    corpora, tasks = load_tasks()
    if args.task and args.subset:
        raise SystemExit("cannot pass both --task and --subset")
    if args.subset:
        subsets = load_subsets()
        if args.subset not in subsets:
            raise SystemExit(f"no such subset: {args.subset} (available: {', '.join(sorted(subsets)) or 'none'})")
        wanted = set(subsets[args.subset])
        tasks = [t for t in tasks if t["id"] in wanted]
    elif args.task:
        unknown = set(args.task) - {t["id"] for t in tasks}
        if unknown:
            raise SystemExit(f"no such task: {', '.join(sorted(unknown))}")
        tasks = [t for t in tasks if t["id"] in args.task]
    check_tmp_space(args.tmp, args.jobs)
    args.claude = shutil.which(args.claude) or sys.exit(f"{args.claude}: not found")
    if "spoor" in args.arm:
        args.spoor = os.path.abspath(shutil.which(args.spoor) or sys.exit(f"{args.spoor}: not found"))
    args.out = os.path.abspath(args.out)
    os.makedirs(args.out, exist_ok=True)
    finished = {(r["task"], r["arm"], r["n"]) for r in saved(args.out) if r["verdict"] != "error"}
    others = {r["model"] for r in saved(args.out)} - {args.model}
    if others:
        raise SystemExit(f"{args.out} holds runs of {', '.join(sorted(others))}; use another --out for each model")
    todo = [(t, arm, n) for n in range(1, args.runs + 1) for t in tasks for arm in args.arm
            if (t["id"], arm, n) not in finished]
    pristine = {name: fetch(name, corpora[name], args.cache) for name in sorted({t["corpus"] for t, _, _ in todo})}
    print(f"{len(todo)} runs to do with {args.model}, at most ${args.max_usd:g} in total and ${args.run_usd:g} each")

    lock, money = threading.Lock(), {"spent": 0.0, "held": 0.0}

    def job(item):
        with lock:
            if money["spent"] + money["held"] + args.run_usd > args.max_usd + 1e-9:
                return item, None
            money["held"] += args.run_usd
        r = None
        try:
            r = one_run(*item, args, pristine[item[0]["corpus"]])
            return item, r
        finally:
            with lock:
                money["held"] -= args.run_usd
                # With no cost reported, count the most that it may have been.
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
            tiers = collections.Counter(h["tier"] for h in r["left"])
            note = r.get("error") or ", ".join([f"{t} {tiers[t]}" for t in TIERS if tiers[t]] + ([f"new {len(r['new'])}"] if r["new"] else []))
            print(f"{r['verdict']:9} {task['id']}.{arm}.{n}  ${r['usd'] or 0:.2f}  {r['seconds']:.0f} s  {note}", flush=True)
    if skipped:
        print(f"\n{skipped} runs not started: they could pass --max-usd {args.max_usd:g}. Run again to go on.")
    print(f"\nspent about ${money['spent']:.2f}\n")
    cmd_report(args)
    return 1 if failed else 0


# ---- report ----------------------------------------------------------------

def saved(out):
    runs = []
    for name in sorted(os.listdir(out)) if os.path.isdir(out) else []:
        if name.endswith(".json"):
            with open(os.path.join(out, name), encoding="utf-8") as fh:
                runs.append(json.load(fh))
    return runs


def wilson(p, n, z=1.96):
    if not n:
        return 0.0, 1.0
    mid, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (mid - half) / (1 + z * z / n)), min(1.0, (mid + half) / (1 + z * z / n))


def share(runs, wanted):
    """Share of tasks where `wanted(run)`, averaged per task, with its 95% interval"""
    by_task = collections.defaultdict(list)
    for r in runs:
        by_task[r["task"]].append(bool(wanted(r)))
    p = sum(sum(v) / len(v) for v in by_task.values()) / len(by_task) if by_task else 0.0
    return p, *wilson(p, len(by_task)), len(by_task)


def _per_task_mean(runs, key):
    by_task = collections.defaultdict(list)
    for r in runs:
        val = r.get(key)
        if val is not None:
            by_task[r["task"]].append(float(val))
    return {t: sum(v) / len(v) for t, v in by_task.items()}


def _usage_tokens(u):
    if not isinstance(u, dict):
        return None
    inp = int(u.get("input_tokens") or 0)
    out = int(u.get("output_tokens") or 0)
    cache_read = int(u.get("cache_read_input_tokens") or 0)
    cache_create = int(u.get("cache_creation_input_tokens") or 0)
    return inp, out, cache_read, cache_create


def print_paired_report(runs):
    done_by_arm = {}
    for arm in ("stock", "spoor"):
        done_by_arm[arm] = [r for r in runs if r["arm"] == arm and r["verdict"] in ("clean", "leftover")]
    if not done_by_arm["stock"] or not done_by_arm["spoor"]:
        return
    common = sorted({r["task"] for r in done_by_arm["stock"]} & {r["task"] for r in done_by_arm["spoor"]})
    if not common:
        return
    common_set = set(common)
    s_runs = [r for r in done_by_arm["stock"] if r["task"] in common_set]
    p_runs = [r for r in done_by_arm["spoor"] if r["task"] in common_set]
    print(f"== paired: stock vs spoor ({len(common)} tasks)")

    def task_left(arm_runs):
        by_t = collections.defaultdict(list)
        for r in arm_runs:
            by_t[r["task"]].append(bool(r["left"]))
        return {t: sum(v) / len(v) for t, v in by_t.items()}

    sl, pl = task_left(s_runs), task_left(p_runs)
    s_left_n = sum(sl[t] > 0 for t in common)
    p_left_n = sum(pl[t] > 0 for t in common)
    diff = [t for t in common if (sl[t] > 0) != (pl[t] > 0)]
    diff_note = f"  (differ: {', '.join(diff)})" if diff else ""
    print(f"   {'leftovers':18} stock {s_left_n}/{len(common)}  spoor {p_left_n}/{len(common)}{diff_note}")

    for label, key, fmt in (("cost (usd)", "usd", "${:.2f}"), ("turns", "turns", "{:.1f}"), ("time (s)", "seconds", "{:.1f}")):
        sm, pm = _per_task_mean(s_runs, key), _per_task_mean(p_runs, key)
        both = [t for t in common if t in sm and t in pm]
        if not both:
            continue
        sv = [sm[t] for t in both]
        pv = [pm[t] for t in both]
        s_tot, p_tot = sum(sv), sum(pv)
        s_med, p_med = statistics.median(sv), statistics.median(pv)
        delta = p_tot - s_tot
        pct = f"{(delta / s_tot) * 100:+.1f}%" if s_tot else "n/a"
        print(f"   {label:18} total {fmt.format(s_tot)} -> {fmt.format(p_tot)} ({pct})  median {fmt.format(s_med)} -> {fmt.format(p_med)}")

    s_den = sum(int(r.get("denied") or 0) for r in s_runs)
    p_den = sum(int(r.get("denied") or 0) for r in p_runs)
    den_note = "  WARNING: spoor had permission denials!" if p_den > 0 else ""
    print(f"   {'permission denials':18} stock {s_den}  spoor {p_den}{den_note}")

    def arm_usage(arm_runs):
        by_t = collections.defaultdict(list)
        for r in arm_runs:
            tok = _usage_tokens(r.get("usage"))
            if tok is not None:
                by_t[r["task"]].append(tok)
        return {t: tuple(sum(x[i] for x in v) / len(v) for i in range(4)) for t, v in by_t.items()}

    su, pu = arm_usage(s_runs), arm_usage(p_runs)
    uboth = [t for t in common if t in su and t in pu]
    if uboth:
        st = [sum(su[t][i] for t in uboth) for i in range(4)]
        pt = [sum(pu[t][i] for t in uboth) for i in range(4)]
        print(f"   {'tokens (' + str(len(uboth)) + ' tasks)':18} in {st[0]:,.0f}->{pt[0]:,.0f}  out {st[1]:,.0f}->{pt[1]:,.0f}  cache_read {st[2]:,.0f}->{pt[2]:,.0f}  cache_create {st[3]:,.0f}->{pt[3]:,.0f}")


def cmd_report(args):
    runs = saved(args.out)
    if not runs:
        print(f"no runs in {args.out}")
        return 1
    tasks = load_tasks()[1]
    subset = getattr(args, "subset", None)
    if subset:
        subsets = load_subsets()
        if subset not in subsets:
            raise SystemExit(f"no such subset: {subset} (available: {', '.join(sorted(subsets)) or 'none'})")
        wanted_ids = set(subsets[subset])
        runs = [r for r in runs if r["task"] in wanted_ids]
        if not runs:
            print(f"no runs for subset {subset} in {args.out}")
            return 1
        total = len(wanted_ids)
    else:
        total = len(tasks)
    style_by_task = {t["id"]: t.get("style", "direct") for t in tasks}

    def task_style(r):
        return r.get("style") or style_by_task.get(r["task"], "direct")

    for arm in sorted({r["arm"] for r in runs}):
        mine = [r for r in runs if r["arm"] == arm]
        done = [r for r in mine if r["verdict"] in ("clean", "leftover")]
        verdicts = collections.Counter(r["verdict"] for r in mine)
        print(f"== {arm}: {len(mine)} runs, model {', '.join(sorted({r['model'] for r in mine}))}")
        print("   " + ", ".join(f"{verdicts[v]} {v}" for v in ("clean", "leftover", "not_done", "error") if verdicts[v]))
        if not done:
            continue
        rows = [("any leftover", done, lambda r: r["left"]),
                ("outside code (no language server sees it)", done, lambda r: any(h["tier"] != "code" for h in r["left"])),
                ("in code, strings or config (may break)", done, lambda r: any(h["tier"] in ("code", "string", "config") for h in r["left"]))]
        for k in ("rename", "move", "remove"):
            rows.append((f"any leftover, {k} tasks", [r for r in done if r["kind"] == k], lambda r: r["left"]))
        for s in STYLES:
            rows.append((f"any leftover, {s} tasks", [r for r in done if task_style(r) == s], lambda r: r["left"]))
        for s in STYLES:
            rows.append((f"outside code, {s} tasks", [r for r in done if task_style(r) == s], lambda r: any(h["tier"] != "code" for h in r["left"])))
        for label, some, wanted in rows:
            if not some:
                continue
            p, low, high, n = share(some, wanted)
            print(f"   {label:44} {p:6.1%} of {n} tasks  (95%: {low:.0%} to {high:.0%})")
        new = sorted({r["task"] for r in done if r["new"]})
        if new:
            print(f"   not counted, look at the patches: new lines with the old name in {', '.join(new)}")
        cost = [r["usd"] for r in mine if r.get("usd") is not None]
        if cost:
            print(f"   cost ${sum(cost):.2f}, ${sum(cost) / len(cost):.2f} per run")
        if arm != "stock":
            continue
        p, low, high, n = share(done, lambda r: r["left"])
        lost = 1 - len(done) / len(mine)
        print("   gate (ADR-0008): ", end="")
        if n < total or lost > 0.10:
            print(f"no verdict: {n} of {total} tasks have a finished run, and {lost:.0%} of the runs failed or did not do the task")
        elif p < THRESHOLD:
            print(f"BELOW {THRESHOLD:.0%}: the problem is too rare, change the bet")
        else:
            print(f"at or above {THRESHOLD:.0%}: the problem is real, go on")
        if low < THRESHOLD < high:
            print(f"   {THRESHOLD:.0%} is inside the interval, so this may be chance. More tasks would narrow it; more runs only help a little.")
    print_paired_report(runs)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "spoor-bench")
    out = os.path.join(os.path.dirname(HERE), "evals", "results", "leftovers")
    c = sub.add_parser("check", help="test the grader; no agent, no cost")
    r = sub.add_parser("run", help="run the agent; spends tokens")
    p = sub.add_parser("report", help="summary of the saved runs")
    r.add_argument("--model", required=True, help="model for claude --model")
    r.add_argument("--max-usd", type=float, required=True, help="start no run that could pass this total")
    r.add_argument("--run-usd", type=float, default=2.0, help="limit of one run (default 2)")
    r.add_argument("--runs", type=int, default=1, help="runs per task (default 1)")
    r.add_argument("--arm", nargs="+", choices=("stock", "spoor"), default=["stock"], help="stock is Claude Code alone (default)")
    r.add_argument("--task", nargs="+", metavar="ID", help="only these tasks")
    r.add_argument("--jobs", type=int, default=3, help="runs at the same time (default 3)")
    r.add_argument("--timeout", type=int, default=1200, help="seconds per run (default 1200)")
    r.add_argument("--claude", default="claude", help="Claude Code binary")
    r.add_argument("--spoor", default="spoor", help="spoor binary, for --arm spoor")
    r.add_argument("--tmp", default=None, help="directory for temporary run copies (defaults to system temp dir)")
    r.add_argument("--keep", action="store_true", help="keep the edited copies")
    for s in (c, r):
        s.add_argument("--cache", default=cache, help=f"where the projects are kept (default {cache})")
    for s in (r, p):
        s.add_argument("--out", default=out, help="folder of the results (default evals/results/leftovers, ignored by git)")
        s.add_argument("--subset", default=None, help="named task subset from leftovers_tasks.json (e.g. compare20)")
    args = ap.parse_args()
    return {"check": cmd_check, "run": cmd_run, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
