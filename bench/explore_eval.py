#!/usr/bin/env python3
"""Large-repo exploration, call-path, impact, and debugging agent eval (ADR-0009 §1).

Runs paired same-day `stock` vs `spoor` Claude Code evaluations over 20 pinned
tasks on 4 large open-source repositories (Python, Go, TypeScript, Rust),
grading answers deterministically without an LLM judge.

Usage:
  bench/explore_eval.py check [--cache DIR]
  bench/explore_eval.py run --model M --max-usd N [--effort E] [--arm stock spoor]
  bench/explore_eval.py report [--out DIR] [--json OUT]

`check` runs at $0 with no agent: it downloads and SHA-256 verifies all 4
corpora, asserts each has >= 2,000 searchable text files and is <= 250 MB
unpacked, verifies every task's ground truth against the real source trees, and
runs built-in unit tests for the grader, `agent_env`, `check_tmp_space`, and
`report`.

`run` skips completed non-error runs already saved in `--out`, so it can be
stopped and resumed safely. Each run copies the target repository into an
isolated temporary directory with its own `TMPDIR`, `SPOOR_CACHE_DIR`,
`SPOOR_RUNTIME_DIR` (0700), and `XDG_STATE_HOME`.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import datetime
import hashlib
import io
import json
import math
import os
import posixpath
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
MANIFEST_PATH = os.path.join(HERE, "explore_tasks.json")

CATEGORIES = ("comprehension", "call_path", "impact", "debugging")
REQUIRED_LANGS = ("python", "go", "typescript", "rust")
MIN_SEARCHABLE_FILES = 2000
MAX_UNPACKED_MB = 250.0
ADR0009_SAVINGS_BAR_PCT = -15.0

EXCLUDED_DIRS = frozenset({
    ".git",
    ".claude",
    ".spoor",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
    "target",
})

USAGE_KEYS = (
    "input_tokens",
    "output_tokens",
    "cache_read_input_tokens",
    "cache_creation_input_tokens",
)

SPOOR_MCP_TOOLS = (
    "mcp__spoor__search_code",
    "mcp__spoor__find_files",
    "mcp__spoor__read_code",
    "mcp__spoor__graph",
    "mcp__spoor__workspace_changes",
    "mcp__spoor__edit_code",
    "mcp__spoor__index_manage",
)

UNIFORM_JSON_INSTRUCTION = (
    "End your response with a concise fenced ```json summary block containing "
    'keys "files" (array of repo-relative paths), "symbols" (array of exact '
    'definition names), and when applicable "call_path" (ordered array of '
    'symbols from caller to callee) and "facts" (array of concise verified findings).'
)

DOC_EXT = (".rst", ".md", ".txt", ".1")
C_LIKE_EXT = (".go", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".css", ".proto", ".c", ".h")
C_TOKEN_RE = re.compile(
    r"""(?P<comment>//[^\n]*|/\*.*?\*/)|(?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`[^`]*`)""",
    re.S,
)
RUST_TOKEN_RE = re.compile(
    r"""(?P<comment>//[^\n]*|/\*.*?\*/)|(?P<string>"(?:\\.|[^"\\\n])*"|'(?:\\(?:[nrt\\'"0]|x[0-9a-fA-F]{2}|u\{[0-9a-fA-F_]+\})|[^'\\\n])')""",
    re.S,
)
JSON_FENCE_RE = re.compile(r"```(?:json|JSON)?[ \t]*\r?\n(.*?)\r?\n[ \t]*```", re.S)
PATH_LINE_SUFFIX_RE = re.compile(r"(?:#L\d+(?:-L?\d+)?|:\d+(?::\d+)?|:L\d+(?:-L?\d+)?)$")
TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|testing|__tests__|testdata|spec|specs|benches|examples)/"
    r"|_test\.(go|py|rs|ts|tsx|js|mjs|cjs)$"
    r"|\.(test|spec)\.(ts|tsx|js|mjs|cjs)$"
    r"|(^|/)test_[^/]+\.py$",
    re.I,
)


# ---- manifest & corpora ----------------------------------------------------

def load_manifest(path=MANIFEST_PATH):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def fetch(name, corpus, cache):
    """Return path to the pristine unpacked corpus, verified against SHA-256."""
    folder = os.path.join(cache, f"{name}-{corpus['sha256'][:12]}")
    root = os.path.join(folder, corpus["root"])
    if os.path.isdir(root):
        return root
    os.makedirs(cache, exist_ok=True)
    req = urllib.request.Request(corpus["url"], headers={"User-Agent": "spoor-explore-eval"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != corpus["sha256"]:
        raise SystemExit(f"{name}: SHA-256 is {digest}, expected {corpus['sha256']}")
    tmp = tempfile.mkdtemp(dir=cache)
    try:
        if corpus["url"].endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                zf.extractall(tmp)
        else:
            with tarfile.open(fileobj=io.BytesIO(data)) as tf:
                tf.extractall(tmp, filter="data")
        os.replace(tmp, folder)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return root


def scan_corpus(root):
    """Walk an unpacked corpus excluding generated/vendor directories.

    Returns (files_dict, total_unpacked_bytes) where files_dict maps
    repo-relative POSIX path -> UTF-8 text for searchable non-binary files.
    """
    files = {}
    total_bytes = 0
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in sorted(dirs) if d not in EXCLUDED_DIRS]
        for name in sorted(names):
            path = os.path.join(folder, name)
            if os.path.islink(path):
                continue
            try:
                sz = os.path.getsize(path)
            except OSError:
                continue
            total_bytes += sz
            if sz > 4_000_000:
                continue
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if rel == ".mcp.json":
                continue
            try:
                with open(path, "rb") as fh:
                    raw = fh.read()
                if b"\x00" in raw[:8192]:
                    continue
                files[rel] = raw.decode("utf-8")
            except (UnicodeDecodeError, OSError):
                continue
    return files, total_bytes


# ---- text normalization & matching -----------------------------------------

def normalize_path(raw):
    """Normalize a repo-relative path citation (slashes, ./ prefix, line suffix)."""
    if not isinstance(raw, str):
        return ""
    s = raw.strip().strip("`'\"")
    s = s.replace("\\", "/")
    s = PATH_LINE_SUFFIX_RE.sub("", s)
    while s.startswith("./"):
        s = s[2:]
    s = re.sub(r"/{2,}", "/", s)
    s = s.lstrip("/")
    if not s:
        return ""
    norm = posixpath.normpath(s)
    return "" if norm in (".", "") else norm


def normalize_symbol(raw):
    """Normalize a cited Definition name (strip backticks, parens, whitespace)."""
    if not isinstance(raw, str):
        return ""
    s = raw.strip().strip("`'\",;:")
    s = re.sub(r"\(.*$", "", s)
    s = s.strip()
    return s


def _symbol_tail(sym):
    """Return bare method/function name after `.` or `::`."""
    if "::" in sym:
        return sym.rsplit("::", 1)[1]
    if "." in sym:
        return sym.rsplit(".", 1)[1]
    return sym


def _symbol_matches(required, candidate):
    """True if candidate matches required Definition name.

    If `required` is bare (no `.` or `::`), it matches any `.` or `::` segment
    of `candidate` (so `Class.method` satisfies both `Class` and `method`). If
    `required` is qualified, `candidate` must match it exactly or as a qualified
    suffix.
    """
    req = normalize_symbol(required)
    cand = normalize_symbol(candidate)
    if not req or not cand:
        return False
    if cand == req:
        return True
    if "." not in req and "::" not in req:
        return req in re.split(r"(?:\.|::)+", cand)
    return cand.endswith("." + req) or cand.endswith("::" + req)


def word_re(symbol):
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(symbol) + r"(?![A-Za-z0-9_])")


def _path_in_text_re(rel_path):
    return re.compile(
        r"(?<![A-Za-z0-9_./-])" + re.escape(rel_path)
        + r"(?:(?:#L\d+(?:-L?\d+)?|:\d+(?::\d+)?|:L\d+(?:-L?\d+)?))?"
        + r"(?![A-Za-z0-9_./-])"
    )


def _collapse_ws(text):
    return re.sub(r"\s+", " ", text).strip()


def _fact_spec(fact):
    """Normalize a fact entry (plain string or {pattern/text, regex}) into (expr, is_regex, label)."""
    if isinstance(fact, dict):
        is_regex = bool(fact.get("regex"))
        expr = fact.get("pattern") if is_regex else fact.get("text", fact.get("pattern", ""))
        label = fact.get("label") or expr
        return str(expr), is_regex, str(label)
    return str(fact), False, str(fact)


def _fact_matches(fact, text):
    expr, is_regex, _ = _fact_spec(fact)
    if not expr:
        return False
    if is_regex:
        return bool(re.search(expr, text, re.I | re.S))
    return _collapse_ws(expr).lower() in _collapse_ws(text).lower()


def _python_spans(text):
    starts, spans, statement_start = [0], [], True
    for line in text.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    middle = getattr(tokenize, "FSTRING_MIDDLE", -1)
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type in (tokenize.COMMENT, tokenize.STRING, middle):
                a = starts[tok.start[0] - 1] + tok.start[1]
                b = starts[tok.end[0] - 1] + tok.end[1]
                docstring = tok.type == tokenize.STRING and statement_start
                spans.append((a, b, "comment" if tok.type == tokenize.COMMENT or docstring else "string"))
            if tok.type not in (tokenize.COMMENT, tokenize.NL):
                statement_start = tok.type in (tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING)
    except (tokenize.TokenError, SyntaxError):
        pass
    return spans


def has_code_reference(path, text, symbol):
    """True if `symbol` appears as a whole word outside comments, strings, and docs."""
    ext = os.path.splitext(path)[1].lower()
    if ext in DOC_EXT:
        return False
    rx = word_re(symbol)
    if ext in (".py", ".pyi"):
        spans = _python_spans(text)
    elif ext == ".rs":
        spans = [(m.start(), m.end(), m.lastgroup) for m in RUST_TOKEN_RE.finditer(text)]
    elif ext in C_LIKE_EXT:
        spans = [(m.start(), m.end(), m.lastgroup) for m in C_TOKEN_RE.finditer(text)]
    else:
        return bool(rx.search(text))
    for match in rx.finditer(text):
        pos = match.start()
        if not any(a <= pos < b for a, b, _ in spans):
            return True
    return False


# ---- deterministic grader --------------------------------------------------

_FENCE_OPEN_RE = re.compile(r"^\s*(`{3,})([A-Za-z0-9_-]*)\s*$")
_FENCE_CLOSE_RE = re.compile(r"^\s*(`{3,})\s*$")


def _extract_json_summary(answer_text):
    """Extract the last fenced JSON dict matching the task summary schema.

    Scans line by line so an earlier plain ``` block cannot swallow a later
    ```json summary block.
    """
    blocks = []
    in_fence = False
    fence_len = 0
    fence_lang = ""
    buf = []
    for line in answer_text.splitlines():
        if not in_fence:
            m = _FENCE_OPEN_RE.match(line)
            if m:
                in_fence = True
                fence_len = len(m.group(1))
                fence_lang = m.group(2).lower()
                buf = []
        else:
            m_close = _FENCE_CLOSE_RE.match(line)
            if m_close and len(m_close.group(1)) >= fence_len:
                if fence_lang in ("", "json"):
                    blocks.append("\n".join(buf))
                in_fence = False
                fence_len = 0
                fence_lang = ""
                buf = []
            else:
                buf.append(line)
    for body in reversed(blocks):
        body = body.strip()
        try:
            obj = json.loads(body)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        if any(isinstance(obj.get(k), list) for k in ("files", "symbols")):
            return obj
    return None


def _flatten_hop_candidates(raw_hops):
    """Flatten call_path entries (strings, arrow-separated strings, or dicts) into symbols."""
    out = []
    for item in raw_hops:
        if isinstance(item, dict):
            sym = item.get("symbol") or item.get("name") or item.get("function") or item.get("callee") or ""
            item = str(sym)
        if not isinstance(item, str):
            continue
        parts = re.split(r"\s*(?:->|→|=>)\s*", item.strip())
        for part in parts:
            part = part.strip().strip("`'\"")
            if not part:
                continue
            # Handle "path/to/file.py:symbol" or "path/to/file.py:12:symbol".
            if "/" in part and ":" in part:
                tail = part.rsplit(":", 1)[1]
                if tail and not tail.isdigit():
                    part = tail
            norm = normalize_symbol(part)
            if norm:
                out.append(norm)
    return out


def _missing_ordered_hops(required_hops, candidate_hops):
    """Return required hops not matched in strictly increasing order."""
    missing = []
    pos = 0
    for req in required_hops:
        found_at = None
        for idx in range(pos, len(candidate_hops)):
            if _symbol_matches(req, candidate_hops[idx]):
                found_at = idx
                break
        if found_at is None:
            missing.append(req)
        else:
            pos = found_at + 1
    return missing


def _missing_ordered_hops_prose(required_hops, answer_text):
    """Return required hops not appearing as whole words in increasing order."""
    missing = []
    pos = 0
    for req in required_hops:
        match = word_re(req).search(answer_text, pos)
        if match is None:
            missing.append(req)
        else:
            pos = match.end()
    return missing


def _prose_has_symbol(req, answer_text):
    if word_re(req).search(answer_text):
        return True
    # Also accept qualified Class.req / mod::req when req is bare.
    if "." not in req and "::" not in req:
        rx = re.compile(r"(?:[A-Za-z0-9_]+(?:\.|::))" + re.escape(req) + r"(?![A-Za-z0-9_])")
        return bool(rx.search(answer_text))
    return False


def grade_answer(task, answer_text, corpus_files):
    """Deterministically grade an agent answer without an LLM judge.

    Returns dict with: verdict, score, parsed_json, missing_files,
    missing_symbols, missing_hops, missing_facts, forbidden_hits, invalid_files.
    """
    req_files = [normalize_path(p) for p in task.get("required_files", [])]
    req_symbols = list(task.get("required_symbols", []))
    req_hops = list(task.get("required_hops", []))
    req_facts = list(task.get("required_facts", []))
    forbidden = {normalize_path(p) for p in task.get("forbidden_files", []) if normalize_path(p)}

    if not isinstance(answer_text, str) or not answer_text.strip():
        return {
            "verdict": "fail",
            "score": 0.0,
            "parsed_json": False,
            "missing_files": list(req_files),
            "missing_symbols": list(req_symbols),
            "missing_hops": list(req_hops),
            "missing_facts": [_fact_spec(f)[2] for f in req_facts],
            "forbidden_hits": [],
            "invalid_files": [],
        }

    obj = _extract_json_summary(answer_text)
    parsed_json = obj is not None
    corpus_set = set(corpus_files) if corpus_files is not None else None

    forbidden_hits = []
    invalid_files = []

    if parsed_json:
        cited_files = [normalize_path(p) for p in obj.get("files", []) if normalize_path(p)]
        cited_file_set = set(cited_files)
        cited_symbols = [normalize_symbol(s) for s in obj.get("symbols", []) if normalize_symbol(s)]
        cited_hops = _flatten_hop_candidates(obj.get("call_path") or [])
        facts_blob = "\n".join(str(x) for x in (obj.get("facts") or []))

        missing_files = [p for p in req_files if p not in cited_file_set]
        # Accept call_path symbols as evidence of cited symbols too.
        all_cited_syms = cited_symbols + cited_hops
        target_sym = task.get("target_symbol") if task.get("category") == "impact" else None
        missing_symbols = []
        for s in req_symbols:
            if any(_symbol_matches(s, c) for c in all_cited_syms):
                continue
            if target_sym and s == target_sym and (
                word_re(s).search(facts_blob) or word_re(s).search(answer_text)
            ):
                continue
            missing_symbols.append(s)
        missing_hops = _missing_ordered_hops(req_hops, cited_hops) if req_hops else []
        # Check facts inside JSON "facts" first, falling back to full answer text
        # so terse JSON blocks with verified prose explanations still grade cleanly.
        missing_facts = [
            _fact_spec(f)[2]
            for f in req_facts
            if not (_fact_matches(f, facts_blob) or _fact_matches(f, answer_text))
        ]

        seen_forb = set()
        seen_inv = set()
        for p in cited_files:
            if p in forbidden and p not in seen_forb:
                forbidden_hits.append(p)
                seen_forb.add(p)
            if corpus_set is not None and p not in corpus_set and p not in seen_inv:
                invalid_files.append(p)
                seen_inv.add(p)
    else:
        norm_text = answer_text.replace("\\", "/")
        norm_text = re.sub(r"(?<![A-Za-z0-9_.-])\./", "", norm_text)
        missing_files = [p for p in req_files if not _path_in_text_re(p).search(norm_text)]
        missing_symbols = [s for s in req_symbols if not _prose_has_symbol(s, answer_text)]
        missing_hops = _missing_ordered_hops_prose(req_hops, answer_text) if req_hops else []
        missing_facts = [_fact_spec(f)[2] for f in req_facts if not _fact_matches(f, answer_text)]

    total = len(req_files) + len(req_symbols) + len(req_hops) + len(req_facts)
    missing_total = len(missing_files) + len(missing_symbols) + len(missing_hops) + len(missing_facts)
    found = max(0, total - missing_total)
    penalties = len(forbidden_hits) + len(invalid_files)

    if total == 0:
        score = 1.0 if penalties == 0 else 0.0
    elif penalties:
        score = round(min(0.99, found / (total + penalties)), 4)
    else:
        score = round(found / total, 4)

    passed = (missing_total == 0) and (penalties == 0)
    return {
        "verdict": "pass" if passed else "fail",
        "score": score,
        "parsed_json": parsed_json,
        "missing_files": missing_files,
        "missing_symbols": missing_symbols,
        "missing_hops": missing_hops,
        "missing_facts": missing_facts,
        "forbidden_hits": forbidden_hits,
        "invalid_files": invalid_files,
    }


# ---- runtime isolation -----------------------------------------------------

def agent_env(run_dir):
    """Build isolated environment for one eval run, stripping Claude Code vars."""
    env = {
        k: v
        for k, v in os.environ.items()
        if k != "CLAUDECODE" and not k.startswith("CLAUDE_CODE_")
    }
    runtime = os.path.join(run_dir, "rt")
    sub_tmp = os.path.join(run_dir, "tmp")
    state = os.path.join(run_dir, "state")
    cache = os.path.join(run_dir, "cache")
    os.makedirs(runtime, mode=0o700, exist_ok=True)
    os.chmod(runtime, 0o700)
    os.makedirs(sub_tmp, exist_ok=True)
    os.makedirs(state, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    env.update(
        SPOOR_CACHE_DIR=cache,
        SPOOR_RUNTIME_DIR=runtime,
        TMPDIR=sub_tmp,
        XDG_STATE_HOME=state,
    )
    return env


def check_tmp_space(tmp_dir, jobs, free_bytes=None):
    """Warn if temporary directory lacks headroom for parallel repo copies."""
    if tmp_dir:
        os.makedirs(tmp_dir, exist_ok=True)
    target = tmp_dir or tempfile.gettempdir()
    free = shutil.disk_usage(target).free if free_bytes is None else free_bytes
    need = max(512 * 1024 * 1024, 300 * 1024 * 1024 * jobs)
    if free < need:
        msg = (
            f"warning: {target} has only {free // (1024 * 1024)} MB free "
            f"(need ~{need // (1024 * 1024)} MB for {jobs} jobs); "
            f"pass --tmp DIR or set TMPDIR=..."
        )
        print(msg, file=sys.stderr)
        return False
    return True


def git(repo, *args):
    ident = [
        "-c", "user.name=bench",
        "-c", "user.email=bench@example.invalid",
        "-c", "commit.gpgsign=false",
        "-c", "core.hooksPath=/dev/null",
    ]
    return subprocess.run(
        ["git", *ident, *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        errors="replace",
    ).stdout


def _normalize_usage(raw):
    if not isinstance(raw, dict):
        return None
    return {k: int(raw.get(k) or 0) for k in USAGE_KEYS}


def _normalize_effort(effort):
    return effort if effort else None


# ---- run -------------------------------------------------------------------

def _probe_spoor_version(spoor_bin):
    try:
        proc = subprocess.run([spoor_bin, "--version"], capture_output=True, text=True, timeout=15)
        line = ((proc.stdout or proc.stderr).strip().splitlines() or [""])[0]
        return line or None
    except (OSError, subprocess.SubprocessError):
        return None


def one_run(task, arm, n, args, pristine, spoor_version):
    tmp_root = getattr(args, "tmp", None)
    if tmp_root:
        os.makedirs(tmp_root, exist_ok=True)
    run_dir = tempfile.mkdtemp(prefix="explore-eval-", dir=tmp_root)
    repo = os.path.join(run_dir, "repo")
    env = agent_env(run_dir)
    base = os.path.join(args.out, f"{task['id']}.{arm}.{n}")
    effort = _normalize_effort(getattr(args, "effort", None))
    result = {
        "task": task["id"],
        "corpus": task["corpus"],
        "category": task["category"],
        "arm": arm,
        "n": n,
        "model": args.model,
        "effort": effort,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "spoor_version": spoor_version,
    }
    try:
        shutil.copytree(pristine, repo, symlinks=True)
        git(repo, "init", "-q")
        git(repo, "add", "-A", "-f")
        git(repo, "commit", "-q", "-m", "baseline")

        corpus_files, _ = scan_corpus(repo)
        cmd = [
            args.claude, "-p",
            "--model", args.model,
            "--output-format", "json",
            "--no-session-persistence",
            "--setting-sources", "project",
            "--strict-mcp-config",
            "--permission-mode", "acceptEdits",
            "--max-budget-usd", str(args.run_usd),
        ]
        if effort is not None:
            cmd += ["--effort", effort]

        allowed = ["Read", "Grep", "Glob", "Bash"]
        if arm == "spoor":
            for step in (
                ["setup", "--agent", "claude", "--scope", "project", "--dir", repo, "--allow-tools"],
                ["index", repo],
            ):
                subprocess.run([args.spoor, *step], env=env, check=True, capture_output=True)
            cmd += ["--mcp-config", os.path.join(repo, ".mcp.json")]
            allowed += list(SPOOR_MCP_TOOLS)
            env = {**env, "PATH": os.path.dirname(args.spoor) + os.pathsep + env.get("PATH", "")}
        cmd += ["--allowedTools", *allowed]

        started = time.monotonic()
        proc = subprocess.Popen(
            cmd,
            cwd=repo,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
        try:
            stdout, stderr = proc.communicate(task["prompt"], timeout=args.timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            stdout, stderr = proc.communicate()
            result["error"] = f"no answer in {args.timeout} s"
        result["seconds"] = round(time.monotonic() - started, 1)

        try:
            envelope = json.loads(stdout)
        except ValueError:
            envelope = {}
            result.setdefault("error", (stderr or stdout).strip()[-400:] or f"exit code {proc.returncode}")
        if envelope.get("is_error"):
            result.setdefault("error", str(envelope.get("subtype") or "") + " " + str(envelope.get("result") or "")[:300])

        result["usd"] = envelope.get("total_cost_usd")
        result["turns"] = envelope.get("num_turns")
        result["denied"] = len(envelope.get("permission_denials") or [])
        result["answer"] = envelope.get("result")
        result["usage"] = _normalize_usage(envelope.get("usage"))

        grade = grade_answer(task, result["answer"], corpus_files)
        if "error" in result:
            grade["verdict"] = "error"
        result["grade"] = grade
        result["verdict"] = grade["verdict"]

        tmp_json = base + ".json.tmp"
        with open(tmp_json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=1, ensure_ascii=False)
        os.replace(tmp_json, base + ".json")
        return result
    finally:
        if arm == "spoor":
            subprocess.run([args.spoor, "daemon", "stop"], env=env, capture_output=True)
        if args.keep:
            print(f"kept {run_dir}", file=sys.stderr)
        else:
            shutil.rmtree(run_dir, ignore_errors=True)


def _filter_tasks(manifest, task_ids=None, subset=None, categories=None, corpora=None):
    tasks = list(manifest["tasks"])
    if task_ids and subset:
        raise SystemExit("cannot pass both --task and --subset")
    if subset:
        subsets = manifest.get("subsets", {})
        if subset not in subsets:
            raise SystemExit(f"no such subset: {subset} (available: {', '.join(sorted(subsets)) or 'none'})")
        wanted = set(subsets[subset])
        tasks = [t for t in tasks if t["id"] in wanted]
    elif task_ids:
        unknown = set(task_ids) - {t["id"] for t in tasks}
        if unknown:
            raise SystemExit(f"no such task: {', '.join(sorted(unknown))}")
        wanted = set(task_ids)
        tasks = [t for t in tasks if t["id"] in wanted]
    if categories:
        wanted_cats = set(categories)
        tasks = [t for t in tasks if t["category"] in wanted_cats]
    if corpora:
        unknown = set(corpora) - set(manifest["corpora"])
        if unknown:
            raise SystemExit(f"no such corpus: {', '.join(sorted(unknown))}")
        wanted_corp = set(corpora)
        tasks = [t for t in tasks if t["corpus"] in wanted_corp]
    return tasks


def saved_runs(out):
    runs = []
    if not os.path.isdir(out):
        return runs
    for name in sorted(os.listdir(out)):
        if name.endswith(".json"):
            with open(os.path.join(out, name), encoding="utf-8") as fh:
                runs.append(json.load(fh))
    return runs


def cmd_run(args):
    manifest = load_manifest()
    corpora = manifest["corpora"]
    tasks = _filter_tasks(manifest, args.task, args.subset, args.category, args.corpus)
    if not tasks:
        raise SystemExit("no tasks match the selected filters")

    check_tmp_space(args.tmp, args.jobs)
    args.claude = shutil.which(args.claude) or sys.exit(f"{args.claude}: not found")
    spoor_version = None
    if "spoor" in args.arm:
        args.spoor = os.path.abspath(shutil.which(args.spoor) or sys.exit(f"{args.spoor}: not found"))
        spoor_version = _probe_spoor_version(args.spoor)

    args.out = os.path.abspath(args.out)
    os.makedirs(args.out, exist_ok=True)
    existing = saved_runs(args.out)
    effort = _normalize_effort(args.effort)
    other_models = {r.get("model") for r in existing} - {args.model}
    if other_models:
        raise SystemExit(f"{args.out} holds runs of model {', '.join(sorted(str(m) for m in other_models))}; use another --out")
    other_efforts = {_normalize_effort(r.get("effort")) for r in existing} - {effort}
    if other_efforts:
        raise SystemExit(
            f"{args.out} holds runs with effort {', '.join(sorted(str(e) for e in other_efforts))}; "
            f"current effort is {effort!r}; use another --out"
        )

    finished = {(r["task"], r["arm"], r["n"]) for r in existing if r.get("verdict") != "error"}
    todo = [
        (t, arm, n)
        for n in range(1, args.runs + 1)
        for t in tasks
        for arm in args.arm
        if (t["id"], arm, n) not in finished
    ]
    pristine = {name: fetch(name, corpora[name], args.cache) for name in sorted({t["corpus"] for t, _, _ in todo})}
    eff_label = effort or "default"
    print(
        f"{len(todo)} runs to do with {args.model} (effort {eff_label}), "
        f"at most ${args.max_usd:g} total and ${args.run_usd:g} each"
    )

    lock, money = threading.Lock(), {"spent": 0.0, "held": 0.0}

    def job(item):
        with lock:
            if money["spent"] + money["held"] + args.run_usd > args.max_usd + 1e-9:
                return item, None
            money["held"] += args.run_usd
        r = None
        try:
            r = one_run(*item, args, pristine[item[0]["corpus"]], spoor_version)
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
            except (subprocess.CalledProcessError, OSError) as exc:
                failed += 1
                print(f"run failed: {exc} {getattr(exc, 'stderr', None) or ''}", file=sys.stderr)
                continue
            if r is None:
                skipped += 1
                continue
            g = r["grade"]
            detail = r.get("error") or (
                f"score={g['score']:.2f} json={int(g['parsed_json'])} "
                f"turns={r.get('turns')} denied={r.get('denied', 0)}"
            )
            print(f"{r['verdict']:5} {task['id']}.{arm}.{n}  ${r.get('usd') or 0:.2f}  {r.get('seconds', 0):.0f}s  {detail}", flush=True)
    if skipped:
        print(f"\n{skipped} runs not started: they could pass --max-usd {args.max_usd:g}. Run again to continue.")
    print(f"\nspent about ${money['spent']:.2f}\n")
    cmd_report(args)
    return 1 if failed else 0


# ---- report ----------------------------------------------------------------

def wilson(p, n, z=1.96):
    if not n:
        return 0.0, 1.0
    mid = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    denom = 1 + z * z / n
    return max(0.0, (mid - half) / denom), min(1.0, (mid + half) / denom)


def accuracy_share(runs):
    """Per-task averaged pass rate with Wilson 95% confidence interval."""
    by_task = collections.defaultdict(list)
    for r in runs:
        by_task[r["task"]].append(r.get("verdict") == "pass")
    n = len(by_task)
    p = sum(sum(v) / len(v) for v in by_task.values()) / n if n else 0.0
    lo, hi = wilson(p, n)
    return {"rate": p, "ci_low": lo, "ci_high": hi, "tasks": n}


def _per_task_mean(runs, key):
    by_task = collections.defaultdict(list)
    for r in runs:
        val = r.get(key)
        if val is not None:
            by_task[r["task"]].append(float(val))
    return {t: sum(v) / len(v) for t, v in by_task.items()}


def _per_task_usage(runs):
    by_task = collections.defaultdict(list)
    for r in runs:
        norm = _normalize_usage(r.get("usage"))
        if norm is not None:
            by_task[r["task"]].append(norm)
    return {
        t: {k: sum(x[k] for x in vals) / len(vals) for k in USAGE_KEYS}
        for t, vals in by_task.items()
    }


def _pct_delta(stock_val, spoor_val):
    if not stock_val:
        return None
    return (spoor_val - stock_val) / stock_val * 100.0


def _fmt_pct(pct):
    return f"{pct:+.1f}%" if pct is not None else "n/a"


def build_report(runs, tasks_meta=None, expected_tasks=None):
    """Compute structured report dict for per-arm metrics and paired comparison."""
    meta = {t["id"]: t for t in (tasks_meta or [])}

    def task_cat(r):
        return r.get("category") or meta.get(r["task"], {}).get("category", "unknown")

    def task_corp(r):
        return r.get("corpus") or meta.get(r["task"], {}).get("corpus", "unknown")

    arms_out = {}
    for arm in sorted({r["arm"] for r in runs}):
        mine = [r for r in runs if r["arm"] == arm]
        done = [r for r in mine if r.get("verdict") in ("pass", "fail")]
        counts = collections.Counter(r.get("verdict", "error") for r in mine)
        by_cat = {}
        for cat in sorted({task_cat(r) for r in done}):
            by_cat[cat] = accuracy_share([r for r in done if task_cat(r) == cat])
        by_corp = {}
        for corp in sorted({task_corp(r) for r in done}):
            by_corp[corp] = accuracy_share([r for r in done if task_corp(r) == corp])

        metrics = {}
        for key in ("usd", "turns", "seconds"):
            vals = [float(r[key]) for r in done if r.get(key) is not None]
            metrics[key] = {
                "count": len(vals),
                "total": sum(vals) if vals else None,
                "median": statistics.median(vals) if vals else None,
            }

        usage_runs = [_normalize_usage(r.get("usage")) for r in done]
        usage_runs = [u for u in usage_runs if u is not None]
        tokens = {}
        for k in USAGE_KEYS:
            vals = [float(u[k]) for u in usage_runs]
            tokens[k] = {
                "count": len(vals),
                "total": sum(vals) if vals else None,
                "median": statistics.median(vals) if vals else None,
            }

        denials = sum(int(r.get("denied") or 0) for r in mine)
        arms_out[arm] = {
            "runs": len(mine),
            "models": sorted({str(r.get("model")) for r in mine}),
            "efforts": sorted({str(_normalize_effort(r.get("effort")) or "default") for r in mine}),
            "verdicts": {v: counts[v] for v in ("pass", "fail", "error") if counts[v]},
            "accuracy": accuracy_share(done),
            "by_category": by_cat,
            "by_corpus": by_corp,
            "metrics": metrics,
            "tokens": tokens,
            "usage_runs": len(usage_runs),
            "missing_usage_runs": len(done) - len(usage_runs),
            "permission_denials": denials,
        }

    paired = None
    s_done = [r for r in runs if r["arm"] == "stock" and r.get("verdict") in ("pass", "fail")]
    p_done = [r for r in runs if r["arm"] == "spoor" and r.get("verdict") in ("pass", "fail")]
    common = sorted({r["task"] for r in s_done} & {r["task"] for r in p_done})
    if common:
        cset = set(common)
        sr = [r for r in s_done if r["task"] in cset]
        pr = [r for r in p_done if r["task"] in cset]
        s_acc = accuracy_share(sr)
        p_acc = accuracy_share(pr)

        s_pass_t = _per_task_mean([{"task": r["task"], "v": 1.0 if r["verdict"] == "pass" else 0.0} for r in sr], "v")
        p_pass_t = _per_task_mean([{"task": r["task"], "v": 1.0 if r["verdict"] == "pass" else 0.0} for r in pr], "v")
        differ = [t for t in common if (s_pass_t[t] >= 0.5) != (p_pass_t[t] >= 0.5)]

        paired_metrics = {}
        for key in ("usd", "turns", "seconds"):
            sm, pm = _per_task_mean(sr, key), _per_task_mean(pr, key)
            both = [t for t in common if t in sm and t in pm]
            if both:
                sv = [sm[t] for t in both]
                pv = [pm[t] for t in both]
                st, pt = sum(sv), sum(pv)
                smed, pmed = statistics.median(sv), statistics.median(pv)
                paired_metrics[key] = {
                    "tasks": len(both),
                    "stock_total": st,
                    "spoor_total": pt,
                    "total_pct_delta": _pct_delta(st, pt),
                    "stock_median": smed,
                    "spoor_median": pmed,
                    "median_pct_delta": _pct_delta(smed, pmed),
                }

        su, pu = _per_task_usage(sr), _per_task_usage(pr)
        uboth = [t for t in common if t in su and t in pu]
        paired_tokens = {}
        if uboth:
            for k in USAGE_KEYS:
                sv = [su[t][k] for t in uboth]
                pv = [pu[t][k] for t in uboth]
                st, pt = sum(sv), sum(pv)
                smed, pmed = statistics.median(sv), statistics.median(pv)
                paired_tokens[k] = {
                    "tasks": len(uboth),
                    "stock_total": st,
                    "spoor_total": pt,
                    "total_pct_delta": _pct_delta(st, pt),
                    "stock_median": smed,
                    "spoor_median": pmed,
                    "median_pct_delta": _pct_delta(smed, pmed),
                }

        s_den = sum(int(r.get("denied") or 0) for r in sr)
        p_den = sum(int(r.get("denied") or 0) for r in pr)

        breakdown = []
        s_usd, p_usd = _per_task_mean(sr, "usd"), _per_task_mean(pr, "usd")
        s_turns, p_turns = _per_task_mean(sr, "turns"), _per_task_mean(pr, "turns")
        s_secs, p_secs = _per_task_mean(sr, "seconds"), _per_task_mean(pr, "seconds")
        for t in common:
            t_sr = [r for r in sr if r["task"] == t]
            t_pr = [r for r in pr if r["task"] == t]
            usd_d = _pct_delta(s_usd[t], p_usd[t]) if t in s_usd and t in p_usd else None
            turns_d = _pct_delta(s_turns[t], p_turns[t]) if t in s_turns and t in p_turns else None
            breakdown.append({
                "task": t,
                "corpus": task_corp(t_sr[0]),
                "category": task_cat(t_sr[0]),
                "stock_verdict": "pass" if s_pass_t[t] >= 0.5 else "fail",
                "spoor_verdict": "pass" if p_pass_t[t] >= 0.5 else "fail",
                "stock_usd": s_usd.get(t),
                "spoor_usd": p_usd.get(t),
                "usd_pct_delta": usd_d,
                "stock_turns": s_turns.get(t),
                "spoor_turns": p_turns.get(t),
                "turns_pct_delta": turns_d,
                "stock_seconds": s_secs.get(t),
                "spoor_seconds": p_secs.get(t),
            })

        acc_ok = p_acc["rate"] + 1e-12 >= s_acc["rate"]
        usd_med_d = paired_metrics.get("usd", {}).get("median_pct_delta")
        turns_med_d = paired_metrics.get("turns", {}).get("median_pct_delta")
        usd_ok = usd_med_d is not None and usd_med_d <= ADR0009_SAVINGS_BAR_PCT + 1e-12
        turns_ok = turns_med_d is not None and turns_med_d <= ADR0009_SAVINGS_BAR_PCT + 1e-12
        if usd_med_d is None and turns_med_d is None:
            bar_status = "no_verdict"
        elif acc_ok and (usd_ok or turns_ok):
            bar_status = "pass"
        else:
            bar_status = "fail"

        paired = {
            "tasks": len(common),
            "expected_tasks": expected_tasks,
            "stock_accuracy": s_acc,
            "spoor_accuracy": p_acc,
            "accuracy_delta_pp": (p_acc["rate"] - s_acc["rate"]) * 100.0,
            "differing_tasks": differ,
            "metrics": paired_metrics,
            "usage_tasks": len(uboth),
            "missing_usage_tasks": len(common) - len(uboth),
            "tokens": paired_tokens,
            "permission_denials": {"stock": s_den, "spoor": p_den},
            "breakdown": breakdown,
            "adr0009_bar": {
                "status": bar_status,
                "accuracy_parity_or_better": acc_ok,
                "median_usd_delta_pct": usd_med_d,
                "median_turns_delta_pct": turns_med_d,
                "meets_usd_bar": usd_ok,
                "meets_turns_bar": turns_ok,
                "threshold_pct": ADR0009_SAVINGS_BAR_PCT,
            },
        }

    return {"arms": arms_out, "paired": paired}


def format_report(report):
    lines = []
    for arm, data in report["arms"].items():
        lines.append(
            f"== {arm}: {data['runs']} runs, model {', '.join(data['models'])}, "
            f"effort {', '.join(data['efforts'])}"
        )
        v_str = ", ".join(f"{data['verdicts'][v]} {v}" for v in ("pass", "fail", "error") if v in data["verdicts"])
        if v_str:
            lines.append(f"   {v_str}")
        acc = data["accuracy"]
        if acc["tasks"]:
            lines.append(
                f"   {'accuracy (overall)':28} {acc['rate']:6.1%} of {acc['tasks']:2d} tasks  "
                f"(95%: {acc['ci_low']:.0%} to {acc['ci_high']:.0%})"
            )
            for cat, cacc in data["by_category"].items():
                lines.append(
                    f"   {'  category: ' + cat:28} {cacc['rate']:6.1%} of {cacc['tasks']:2d} tasks  "
                    f"(95%: {cacc['ci_low']:.0%} to {cacc['ci_high']:.0%})"
                )
            for corp, cacc in data["by_corpus"].items():
                lines.append(
                    f"   {'  corpus: ' + corp:28} {cacc['rate']:6.1%} of {cacc['tasks']:2d} tasks  "
                    f"(95%: {cacc['ci_low']:.0%} to {cacc['ci_high']:.0%})"
                )
            for key, label, fmt in (("usd", "cost (usd)", "${:.2f}"), ("turns", "turns", "{:.1f}"), ("seconds", "time (s)", "{:.1f}")):
                m = data["metrics"][key]
                if m["count"]:
                    lines.append(
                        f"   {label:28} total {fmt.format(m['total'])}  median {fmt.format(m['median'])}"
                    )
            if data["usage_runs"]:
                t = data["tokens"]
                lines.append(
                    f"   tokens ({data['usage_runs']} runs)"
                    + f"           in {t['input_tokens']['total']:,.0f} (med {t['input_tokens']['median']:,.0f})  "
                    + f"out {t['output_tokens']['total']:,.0f} (med {t['output_tokens']['median']:,.0f})  "
                    + f"cache_read {t['cache_read_input_tokens']['total']:,.0f}  "
                    + f"cache_create {t['cache_creation_input_tokens']['total']:,.0f}"
                )
            if data["missing_usage_runs"]:
                lines.append(f"   note: {data['missing_usage_runs']} finished run(s) missing usage tokens")
            den_warn = "  WARNING: permission denials!" if data["permission_denials"] > 0 else ""
            lines.append(f"   {'permission denials':28} {data['permission_denials']}{den_warn}")

    paired = report["paired"]
    if paired:
        lines.append(f"\n== paired: stock vs spoor ({paired['tasks']} common tasks)")
        sa, pa = paired["stock_accuracy"], paired["spoor_accuracy"]
        diff_note = f"  (differ: {', '.join(paired['differing_tasks'])})" if paired["differing_tasks"] else ""
        lines.append(
            f"   {'accuracy':20} stock {sa['rate']:.1%} -> spoor {pa['rate']:.1%} "
            f"({paired['accuracy_delta_pp']:+.1f} pp){diff_note}"
        )
        for key, label, fmt in (("usd", "cost (usd)", "${:.2f}"), ("turns", "turns", "{:.1f}"), ("seconds", "time (s)", "{:.1f}")):
            m = paired["metrics"].get(key)
            if not m:
                continue
            lines.append(
                f"   {label:20} total {fmt.format(m['stock_total'])} -> {fmt.format(m['spoor_total'])} "
                f"({_fmt_pct(m['total_pct_delta'])})  "
                f"median {fmt.format(m['stock_median'])} -> {fmt.format(m['spoor_median'])} "
                f"({_fmt_pct(m['median_pct_delta'])})"
            )
        den = paired["permission_denials"]
        den_warn = "  WARNING: spoor had permission denials!" if den["spoor"] > 0 else (
            "  WARNING: stock had permission denials!" if den["stock"] > 0 else ""
        )
        lines.append(f"   {'permission denials':20} stock {den['stock']}  spoor {den['spoor']}{den_warn}")
        if paired["tokens"]:
            parts = []
            for k, short in (
                ("input_tokens", "in"),
                ("output_tokens", "out"),
                ("cache_read_input_tokens", "cache_read"),
                ("cache_creation_input_tokens", "cache_create"),
            ):
                tk = paired["tokens"][k]
                parts.append(
                    f"{short} {tk['stock_total']:,.0f}->{tk['spoor_total']:,.0f} "
                    f"(med {tk['stock_median']:,.0f}->{tk['spoor_median']:,.0f}, {_fmt_pct(tk['median_pct_delta'])})"
                )
            lines.append(f"   tokens ({paired['usage_tasks']} tasks):    " + "  ".join(parts))
        if paired["missing_usage_tasks"]:
            lines.append(
                f"   note: {paired['missing_usage_tasks']} paired task(s) missing usage on one or both arms; "
                "excluded from token totals/medians"
            )

        lines.append("\n   per-task breakdown:")
        lines.append(
            f"   {'task':34} {'cat':14} {'stock':18} {'spoor':18} {'usd%':>7} {'turns%':>7}"
        )
        for row in paired["breakdown"]:
            s_u = f"${row['stock_usd']:.2f}" if row["stock_usd"] is not None else "n/a"
            p_u = f"${row['spoor_usd']:.2f}" if row["spoor_usd"] is not None else "n/a"
            s_t = f"{row['stock_turns']:.0f}t" if row["stock_turns"] is not None else "n/a"
            p_t = f"{row['spoor_turns']:.0f}t" if row["spoor_turns"] is not None else "n/a"
            s_cell = f"{row['stock_verdict']} {s_u}/{s_t}"
            p_cell = f"{row['spoor_verdict']} {p_u}/{p_t}"
            lines.append(
                f"   {row['task']:34} {row['category']:14} {s_cell:18} {p_cell:18} "
                f"{_fmt_pct(row['usd_pct_delta']):>7} {_fmt_pct(row['turns_pct_delta']):>7}"
            )

        bar = paired["adr0009_bar"]
        exp = paired.get("expected_tasks")
        cov = f" (provisional: {paired['tasks']}/{exp} tasks)" if exp and paired["tasks"] < exp else ""
        if bar["status"] == "no_verdict":
            lines.append(f"\n   ADR-0009 bar: NO VERDICT (missing paired cost/turns){cov}")
        elif bar["status"] == "pass":
            lines.append(
                f"\n   ADR-0009 bar: PASS{cov} "
                f"(acc parity/better, median usd {_fmt_pct(bar['median_usd_delta_pct'])}, "
                f"median turns {_fmt_pct(bar['median_turns_delta_pct'])}; target <= {bar['threshold_pct']:.0f}%)"
            )
        else:
            lines.append(
                f"\n   ADR-0009 bar: FAIL{cov} "
                f"(acc parity/better={bar['accuracy_parity_or_better']}, "
                f"median usd {_fmt_pct(bar['median_usd_delta_pct'])}, "
                f"median turns {_fmt_pct(bar['median_turns_delta_pct'])}; target <= {bar['threshold_pct']:.0f}%)"
            )
    return "\n".join(lines)


def cmd_report(args):
    runs = saved_runs(args.out)
    if not runs:
        print(f"no runs in {args.out}")
        return 1
    manifest = load_manifest()
    selected = _filter_tasks(
        manifest,
        getattr(args, "task", None),
        getattr(args, "subset", None),
        getattr(args, "category", None),
        getattr(args, "corpus", None),
    )
    selected_ids = {t["id"] for t in selected}
    runs = [r for r in runs if r["task"] in selected_ids]
    if not runs:
        print(f"no runs matching filters in {args.out}")
        return 1
    report = build_report(runs, tasks_meta=manifest["tasks"], expected_tasks=len(selected_ids))
    print(format_report(report))
    json_out = getattr(args, "json", None)
    if json_out:
        out_path = os.path.abspath(json_out)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        tmp = out_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, out_path)
    return 0


# ---- check & built-in self-tests -------------------------------------------

def _synthetic_complete_json(task):
    obj = {
        "files": list(task["required_files"]),
        "symbols": list(task["required_symbols"]),
    }
    if task.get("required_hops"):
        obj["call_path"] = list(task["required_hops"])
    if task.get("required_facts"):
        obj["facts"] = [_fact_spec(f)[0] if not _fact_spec(f)[1] else _fact_spec(f)[2] for f in task["required_facts"]]
    return "Summary follows.\n\n```json\n" + json.dumps(obj, indent=2) + "\n```"


def _synthetic_complete_prose(task):
    lines = ["I traced the relevant code:"]
    lines.append("Files: " + ", ".join(task["required_files"]))
    lines.append("Symbols: " + ", ".join(task["required_symbols"]))
    if task.get("required_hops"):
        lines.append("Call path: " + " -> ".join(task["required_hops"]))
    if task.get("required_facts"):
        lines.append("Findings: " + "; ".join(_fact_spec(f)[2] for f in task["required_facts"]))
    return "\n".join(lines)


def _run_self_tests():
    """Run built-in unit tests for grader normalization, agent_env, tmp check, and report."""
    failures = []

    def expect(cond, msg):
        if not cond:
            failures.append(msg)

    # 1. Path & symbol normalization + bare method matching.
    norm_task = {
        "id": "unit-norm",
        "required_files": ["pkg/mod/file.py", "pkg/mod/other.rs"],
        "required_symbols": ["execute", "handle"],
        "required_hops": ["entry", "middle", "leaf"],
        "required_facts": ["default timeout is 30"],
        "forbidden_files": ["pkg/mod/file_test.py"],
    }
    corpus = {"pkg/mod/file.py", "pkg/mod/other.rs", "pkg/mod/file_test.py"}
    ans_norm = (
        "Done.\n```json\n"
        + json.dumps({
            "files": ["./pkg\\mod\\file.py:L42", "pkg/mod/other.rs#L10-L20"],
            "symbols": ["Runner.execute()", "worker::handle"],
            "call_path": ["app.entry -> svc::middle() -> pkg/mod/other.rs:leaf"],
            "facts": ["Default   timeout is 30 seconds."],
        })
        + "\n```"
    )
    g = grade_answer(norm_task, ans_norm, corpus)
    expect(g["verdict"] == "pass" and g["parsed_json"] and g["score"] == 1.0, f"norm json failed: {g}")

    # Forbidden file in prose does not fail when not in JSON files.
    ans_prose_forb = (
        "Checked pkg/mod/file.py and pkg/mod/other.rs (excluded pkg/mod/file_test.py). "
        "Symbols: Runner.execute, worker::handle. Call path: entry -> middle -> leaf. "
        "The default timeout is 30."
    )
    gp = grade_answer(norm_task, ans_prose_forb, corpus)
    expect(gp["verdict"] == "pass" and not gp["parsed_json"], f"prose fallback failed: {gp}")

    # Forbidden file explicitly listed in JSON fails.
    ans_forb = "```json\n" + json.dumps({
        "files": ["pkg/mod/file.py", "pkg/mod/other.rs", "pkg/mod/file_test.py"],
        "symbols": ["execute", "handle"],
        "call_path": ["entry", "middle", "leaf"],
        "facts": ["default timeout is 30"],
    }) + "\n```"
    gf = grade_answer(norm_task, ans_forb, corpus)
    expect(gf["verdict"] == "fail" and gf["forbidden_hits"] == ["pkg/mod/file_test.py"], f"forbidden check failed: {gf}")

    # Reversed call_path fails.
    ans_rev = "```json\n" + json.dumps({
        "files": ["pkg/mod/file.py", "pkg/mod/other.rs"],
        "symbols": ["execute", "handle"],
        "call_path": ["leaf", "middle", "entry"],
        "facts": ["default timeout is 30"],
    }) + "\n```"
    gr = grade_answer(norm_task, ans_rev, corpus)
    expect(gr["verdict"] == "fail" and bool(gr["missing_hops"]), f"reversed hop check failed: {gr}")

    # Empty answer fails.
    ge = grade_answer(norm_task, "   ", corpus)
    expect(ge["verdict"] == "fail" and ge["score"] == 0.0, f"empty answer check failed: {ge}")

    # Multiple JSON fences: last valid matching fence wins.
    ans_multi = (
        "```json\n{\"unrelated\": true}\n```\n"
        "```json\n" + json.dumps({
            "files": ["pkg/mod/file.py", "pkg/mod/other.rs"],
            "symbols": ["execute", "handle"],
            "call_path": ["entry", "middle", "leaf"],
            "facts": ["default timeout is 30"],
        }) + "\n```\n"
        "```json\n{\"note\": \"trailing non-summary\"}\n```"
    )
    gm = grade_answer(norm_task, ans_multi, corpus)
    expect(gm["verdict"] == "pass" and gm["parsed_json"], f"multi-fence selection failed: {gm}")

    # 2. agent_env isolation & 0700 runtime dir.
    saved_env = dict(os.environ)
    try:
        os.environ["CLAUDECODE"] = "1"
        os.environ["CLAUDE_CODE_SESSION_ID"] = "abc"
        os.environ["CLAUDE_CODE_CUSTOM_TEST"] = "xyz"
        with tempfile.TemporaryDirectory() as td:
            env = agent_env(td)
            expect("CLAUDECODE" not in env, "agent_env kept CLAUDECODE")
            expect(not any(k.startswith("CLAUDE_CODE_") for k in env), "agent_env kept CLAUDE_CODE_*")
            expect(env["TMPDIR"] == os.path.join(td, "tmp"), "agent_env TMPDIR mismatch")
            expect(env["SPOOR_CACHE_DIR"] == os.path.join(td, "cache"), "agent_env SPOOR_CACHE_DIR mismatch")
            expect(env["SPOOR_RUNTIME_DIR"] == os.path.join(td, "rt"), "agent_env SPOOR_RUNTIME_DIR mismatch")
            mode = os.stat(env["SPOOR_RUNTIME_DIR"]).st_mode & 0o777
            expect(mode == 0o700, f"agent_env runtime dir mode is {oct(mode)}, expected 0o700")
    finally:
        os.environ.clear()
        os.environ.update(saved_env)

    # 3. check_tmp_space warning.
    with tempfile.TemporaryDirectory() as td:
        err_buf = io.StringIO()
        with contextlib.redirect_stderr(err_buf):
            ok_low = check_tmp_space(td, jobs=2, free_bytes=100 * 1024 * 1024)
        expect(not ok_low and "warning:" in err_buf.getvalue(), "check_tmp_space did not warn on low space")
        err_buf2 = io.StringIO()
        with contextlib.redirect_stderr(err_buf2):
            ok_hi = check_tmp_space(td, jobs=2, free_bytes=2 * 1024 * 1024 * 1024)
        expect(ok_hi and err_buf2.getvalue() == "", "check_tmp_space warned unexpectedly on plenty of space")

    # 4. report unit tests: complete, partial, wrong, missing usage on one arm,
    #    permission denials warning, Wilson 95% CIs, paired medians/totals, ADR-0009 bar.
    sample_runs = [
        {"task": "t1", "corpus": "py", "category": "comprehension", "arm": "stock", "n": 1, "model": "m",
         "effort": "high", "verdict": "pass", "usd": 1.00, "turns": 20, "seconds": 100.0, "denied": 0,
         "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 5000, "cache_creation_input_tokens": 300}},
        {"task": "t1", "corpus": "py", "category": "comprehension", "arm": "spoor", "n": 1, "model": "m",
         "effort": "high", "verdict": "pass", "usd": 0.70, "turns": 14, "seconds": 70.0, "denied": 2,
         "usage": {"input_tokens": 700, "output_tokens": 150, "cache_read_input_tokens": 3000, "cache_creation_input_tokens": 200}},
        {"task": "t2", "corpus": "go", "category": "call_path", "arm": "stock", "n": 1, "model": "m",
         "effort": "high", "verdict": "fail", "usd": 2.00, "turns": 30, "seconds": 150.0, "denied": 0,
         "usage": {"input_tokens": 2000, "output_tokens": 400, "cache_read_input_tokens": 9000, "cache_creation_input_tokens": 500}},
        # Missing usage on spoor arm for t2.
        {"task": "t2", "corpus": "go", "category": "call_path", "arm": "spoor", "n": 1, "model": "m",
         "effort": "high", "verdict": "pass", "usd": 1.50, "turns": 24, "seconds": 120.0, "denied": 0,
         "usage": None},
    ]
    rep = build_report(sample_runs, expected_tasks=2)
    text = format_report(rep)
    expect(rep["paired"]["tasks"] == 2, f"paired tasks != 2: {rep['paired']}")
    expect(rep["paired"]["usage_tasks"] == 1 and rep["paired"]["missing_usage_tasks"] == 1, f"missing usage mismatch: {rep['paired']}")
    expect(abs(rep["paired"]["metrics"]["usd"]["stock_total"] - 3.00) < 1e-9, "stock usd total mismatch")
    expect(abs(rep["paired"]["metrics"]["usd"]["spoor_total"] - 2.20) < 1e-9, "spoor usd total mismatch")
    expect(abs(rep["paired"]["metrics"]["usd"]["stock_median"] - 1.50) < 1e-9, "stock usd median mismatch")
    expect(abs(rep["paired"]["metrics"]["usd"]["spoor_median"] - 1.10) < 1e-9, "spoor usd median mismatch")
    expect(rep["paired"]["adr0009_bar"]["status"] == "pass", f"ADR-0009 bar should pass: {rep['paired']['adr0009_bar']}")
    expect("WARNING: spoor had permission denials!" in text, "missing permission denial warning")
    expect("95%:" in text, "missing Wilson 95% CI in formatted report")
    expect("ADR-0009 bar: PASS" in text, "missing ADR-0009 PASS line")
    expect("missing usage" in text, "missing usage exclusion note")

    # Verify ADR-0009 FAIL when savings < 15% or accuracy drops.
    fail_runs = [
        {"task": "t1", "corpus": "py", "category": "debugging", "arm": "stock", "n": 1, "model": "m",
         "verdict": "pass", "usd": 1.00, "turns": 10, "seconds": 50.0, "denied": 0},
        {"task": "t1", "corpus": "py", "category": "debugging", "arm": "spoor", "n": 1, "model": "m",
         "verdict": "pass", "usd": 0.90, "turns": 9, "seconds": 48.0, "denied": 0},
    ]
    rep_fail = build_report(fail_runs, expected_tasks=1)
    expect(rep_fail["paired"]["adr0009_bar"]["status"] == "fail", "ADR-0009 bar should fail at -10%")

    acc_drop_runs = [
        {"task": "t1", "corpus": "py", "category": "debugging", "arm": "stock", "n": 1, "model": "m",
         "verdict": "pass", "usd": 1.00, "turns": 10, "seconds": 50.0, "denied": 0},
        {"task": "t1", "corpus": "py", "category": "debugging", "arm": "spoor", "n": 1, "model": "m",
         "verdict": "fail", "usd": 0.50, "turns": 5, "seconds": 25.0, "denied": 0},
    ]
    rep_drop = build_report(acc_drop_runs, expected_tasks=1)
    expect(rep_drop["paired"]["adr0009_bar"]["status"] == "fail", "ADR-0009 bar should fail when accuracy drops")

    # Earlier plain ``` fence must not swallow a later ```json summary fence.
    fence_answer = (
        "Snippet:\n```\nfn demo() {}\n```\n\nSummary:\n```json\n"
        + json.dumps({
            "files": ["pkg/mod/file.py", "pkg/mod/other.rs"],
            "symbols": ["execute", "handle"],
            "call_path": ["entry", "middle", "leaf"],
            "facts": ["default timeout is 30"],
        })
        + "\n```\n"
    )
    g_fence = grade_answer(norm_task, fence_answer, corpus)
    expect(g_fence["verdict"] == "pass" and g_fence["parsed_json"], f"plain fence swallowed json fence: {g_fence}")

    # Bare class/method names match any segment of qualified Class.method or mod::fn.
    expect(_symbol_matches("ConnectionMetadataBuilder", "ConnectionMetadataBuilder.build"), "bare class failed to match Class.method")
    expect(_symbol_matches("EntityPersistExecutor", "EntityPersistExecutor.execute"), "bare class failed to match EntityPersistExecutor.execute")
    expect(_symbol_matches("build", "ConnectionMetadataBuilder.build"), "bare method failed to match Class.method")
    expect(not _symbol_matches("Other.build", "ConnectionMetadataBuilder.build"), "wrong qualified symbol unexpectedly matched")

    # Impact task accepts target_symbol in prose/facts when JSON symbols lists callers.
    imp_task = {
        "id": "unit-impact",
        "corpus": "unit",
        "category": "impact",
        "target_symbol": "shorten",
        "required_files": ["pkg/caller.ts"],
        "required_symbols": ["shorten"],
    }
    imp_ans = (
        "Direct callers of `shorten`:\n```json\n"
        + json.dumps({"files": ["pkg/caller.ts"], "symbols": ["DriverUtils.buildAlias"]})
        + "\n```"
    )
    g_imp = grade_answer(imp_task, imp_ans, {"pkg/caller.ts"})
    expect(g_imp["verdict"] == "pass" and g_imp["parsed_json"], f"impact target_symbol in prose failed: {g_imp}")

    # regrade flips verdict in dry-run without mutating disk, and updates atomically with --write.
    rg_tmp = tempfile.mkdtemp(prefix="explore-regrade-test-")
    try:
        rg_file = os.path.join(rg_tmp, "unit-impact.spoor.1.json")
        orig_run = {
            "task": "unit-impact",
            "corpus": "unit",
            "category": "impact",
            "arm": "spoor",
            "n": 1,
            "model": "m",
            "verdict": "fail",
            "usd": 0.1,
            "turns": 2,
            "seconds": 3.0,
            "denied": 0,
            "answer": imp_ans,
            "grade": {"verdict": "fail", "score": 0.5},
        }
        with open(rg_file, "w", encoding="utf-8") as fh:
            json.dump(orig_run, fh)
        rg_manifest = {"corpora": {"unit": {}}, "tasks": [imp_task], "subsets": {}}
        orig_load = globals()["load_manifest"]
        orig_fetch = globals()["fetch"]
        orig_scan = globals()["scan_corpus"]
        globals()["load_manifest"] = lambda: rg_manifest
        globals()["fetch"] = lambda n, c, d: rg_tmp
        globals()["scan_corpus"] = lambda r: ({"pkg/caller.ts": ""}, 0)
        try:
            ns_dry = argparse.Namespace(out=rg_tmp, cache=rg_tmp, write=False, json=None, task=None, subset=None, category=None, corpus=None)
            buf = io.StringIO()
            old_stdout = sys.stdout
            sys.stdout = buf
            try:
                rc = cmd_regrade(ns_dry)
            finally:
                sys.stdout = old_stdout
            expect(rc == 0 and "fail -> pass" in buf.getvalue(), f"regrade dry-run output unexpected: {buf.getvalue()}")
            with open(rg_file, encoding="utf-8") as fh:
                expect(json.load(fh)["verdict"] == "fail", "regrade dry-run mutated file on disk")

            ns_write = argparse.Namespace(out=rg_tmp, cache=rg_tmp, write=True, json=None, task=None, subset=None, category=None, corpus=None)
            sys.stdout = io.StringIO()
            try:
                rc2 = cmd_regrade(ns_write)
            finally:
                sys.stdout = old_stdout
            with open(rg_file, encoding="utf-8") as fh:
                expect(rc2 == 0 and json.load(fh)["verdict"] == "pass", "regrade --write did not update verdict")
        finally:
            globals()["load_manifest"] = orig_load
            globals()["fetch"] = orig_fetch
            globals()["scan_corpus"] = orig_scan
    finally:
        shutil.rmtree(rg_tmp, ignore_errors=True)

    return failures


def cmd_check(args):
    manifest = load_manifest()
    corpora = manifest["corpora"]
    tasks = manifest["tasks"]
    subsets = manifest.get("subsets", {})

    bad = 0
    print("== corpora")
    trees = {}
    langs = set()
    for name, meta in corpora.items():
        lang = str(meta.get("language", "")).lower()
        langs.add(lang)
        root = fetch(name, meta, args.cache)
        files, total_bytes = scan_corpus(root)
        unpacked_mb = total_bytes / (1024 * 1024)
        trees[name] = files
        probs = []
        if len(files) < MIN_SEARCHABLE_FILES:
            probs.append(f"only {len(files)} searchable files (< {MIN_SEARCHABLE_FILES})")
        if unpacked_mb > MAX_UNPACKED_MB:
            probs.append(f"{unpacked_mb:.1f} MB unpacked (> {MAX_UNPACKED_MB:.0f} MB)")
        bad += bool(probs)
        status = "; ".join(probs) or "ok"
        print(f"   {name:16} {lang:12} {len(files):6d} files  {unpacked_mb:6.1f} MB  {status}")

    missing_langs = [l for l in REQUIRED_LANGS if l not in langs]
    if missing_langs:
        bad += 1
        print(f"   ERROR: missing required languages: {', '.join(missing_langs)}")
    if len(corpora) != 4:
        bad += 1
        print(f"   ERROR: expected 4 corpora, found {len(corpora)}")

    print("\n== tasks")
    seen_ids = set()
    task_bad = 0
    cat_counts = collections.Counter()
    corp_counts = collections.Counter()
    print(f"   {'task':36} {'corpus':12} {'category':14} {'f':>2} {'s':>2} {'h':>2} {'k':>2}  status")
    for task in tasks:
        probs = []
        tid = task["id"]
        corp = task["corpus"]
        cat = task["category"]
        if tid in seen_ids:
            probs.append("duplicate task id")
        seen_ids.add(tid)
        if cat not in CATEGORIES:
            probs.append(f"unknown category {cat!r}")
        if corp not in trees:
            probs.append(f"unknown corpus {corp!r}")
            bad += 1
            task_bad += 1
            print(f"   {tid:36} {corp:12} {cat:14}  -  -  -  -  {'; '.join(probs)}")
            continue
        cat_counts[cat] += 1
        corp_counts[corp] += 1

        prompt = task.get("prompt", "")
        plower = prompt.lower()
        for banned in ("spoor", "no_ignore", "include_noise"):
            if banned in plower:
                probs.append(f"prompt mentions {banned!r}")
        if not prompt.rstrip().endswith(UNIFORM_JSON_INSTRUCTION):
            probs.append("prompt missing uniform JSON instruction suffix")

        files = trees[corp]
        req_files = [normalize_path(p) for p in task.get("required_files", [])]
        req_syms = task.get("required_symbols", [])
        req_hops = task.get("required_hops", [])
        req_facts = task.get("required_facts", [])
        forb_files = [normalize_path(p) for p in task.get("forbidden_files", [])]
        anchors = task.get("verify_anchors", [])

        if not req_files:
            probs.append("no required_files")
        if not req_syms:
            probs.append("no required_symbols")
        if not anchors:
            probs.append("no verify_anchors")

        missing_req_files = [p for p in req_files if p not in files]
        if missing_req_files:
            probs.append(f"missing required_files: {missing_req_files}")
        overlap = sorted(set(req_files) & set(forb_files))
        if overlap:
            probs.append(f"forbidden overlaps required: {overlap}")
        missing_forb = [p for p in forb_files if p not in files]
        if missing_forb:
            probs.append(f"missing forbidden_files: {missing_forb}")

        for anc in anchors:
            ap = normalize_path(anc.get("file", ""))
            at = anc.get("text", "")
            if ap not in files:
                probs.append(f"anchor file missing: {ap}")
            elif not at or at not in files[ap]:
                probs.append(f"anchor text not found in {ap}: {at[:50]!r}")

        req_blob = "\n".join(files[p] for p in req_files if p in files)
        for sym in req_syms:
            tail = _symbol_tail(sym)
            if not word_re(tail).search(req_blob):
                probs.append(f"symbol not found in required_files: {sym}")

        if cat == "call_path":
            if not (3 <= len(req_hops) <= 5):
                probs.append(f"call_path needs 3-5 hops, got {len(req_hops)}")
            for hop in req_hops:
                tail = _symbol_tail(hop)
                if not word_re(tail).search(req_blob):
                    probs.append(f"hop not found in required_files: {hop}")

        if cat in ("debugging", "comprehension") and not req_facts:
            probs.append(f"{cat} task has no required_facts")
        for fact in req_facts:
            expr, is_regex, label = _fact_spec(fact)
            if not _fact_matches(fact, req_blob):
                # Allow verifying facts with `corpus_anchor` when wording paraphrases code.
                anchor_expr = fact.get("corpus_anchor") if isinstance(fact, dict) else None
                if not (anchor_expr and anchor_expr in req_blob):
                    probs.append(f"fact not verifiable in required_files: {label}")

        if cat == "impact":
            target = task.get("target_symbol") or req_syms[0]
            for p in req_files:
                if TEST_PATH_RE.search(p):
                    probs.append(f"impact required_file looks like test path: {p}")
                if p in files and not has_code_reference(p, files[p], target):
                    probs.append(f"impact file lacks non-comment/string code ref to {target}: {p}")

        # Synthetic grader checks per task.
        corpus_keys = set(files)
        g_json = grade_answer(task, _synthetic_complete_json(task), corpus_keys)
        if g_json["verdict"] != "pass" or not g_json["parsed_json"] or g_json["score"] != 1.0:
            probs.append(f"synthetic complete JSON failed: {g_json}")

        g_prose = grade_answer(task, _synthetic_complete_prose(task), corpus_keys)
        if g_prose["verdict"] != "pass" or g_prose["parsed_json"] or g_prose["score"] != 1.0:
            probs.append(f"synthetic complete prose failed: {g_prose}")

        partial_missing_file = {
            "files": req_files[:-1],
            "symbols": req_syms,
            "call_path": req_hops,
            "facts": [_fact_spec(f)[2] for f in req_facts],
        }
        g_pf = grade_answer(task, "```json\n" + json.dumps(partial_missing_file) + "\n```", corpus_keys)
        if g_pf["verdict"] != "fail" or not g_pf["missing_files"]:
            probs.append(f"synthetic missing-file did not fail: {g_pf}")

        partial_missing_sym = {
            "files": req_files,
            "symbols": req_syms[:-1],
            "call_path": [],
            "facts": [_fact_spec(f)[2] for f in req_facts],
        }
        g_ps = grade_answer(task, "```json\n" + json.dumps(partial_missing_sym) + "\n```", corpus_keys)
        if g_ps["verdict"] != "fail":
            probs.append(f"synthetic missing-symbol did not fail: {g_ps}")

        if req_facts:
            partial_missing_fact = {
                "files": req_files,
                "symbols": req_syms,
                "call_path": req_hops,
                "facts": [_fact_spec(f)[2] for f in req_facts[:-1]],
            }
            g_pk = grade_answer(task, "```json\n" + json.dumps(partial_missing_fact) + "\n```", corpus_keys)
            if g_pk["verdict"] != "fail" or not g_pk["missing_facts"]:
                probs.append(f"synthetic missing-fact did not fail: {g_pk}")

        if req_hops:
            partial_rev = {
                "files": req_files,
                "symbols": req_syms,
                "call_path": list(reversed(req_hops)),
                "facts": [_fact_spec(f)[2] for f in req_facts],
            }
            g_rev = grade_answer(task, "```json\n" + json.dumps(partial_rev) + "\n```", corpus_keys)
            if g_rev["verdict"] != "fail" or not g_rev["missing_hops"]:
                probs.append(f"synthetic reversed call_path did not fail: {g_rev}")

        wrong_halluc = {
            "files": req_files + ["does/not/exist/hallucinated.xyz"],
            "symbols": req_syms,
            "call_path": req_hops,
            "facts": [_fact_spec(f)[2] for f in req_facts],
        }
        g_wh = grade_answer(task, "```json\n" + json.dumps(wrong_halluc) + "\n```", corpus_keys)
        if g_wh["verdict"] != "fail" or "does/not/exist/hallucinated.xyz" not in g_wh["invalid_files"]:
            probs.append(f"synthetic hallucinated file did not fail: {g_wh}")

        if forb_files:
            with_forb = {
                "files": req_files + [forb_files[0]],
                "symbols": req_syms,
                "call_path": req_hops,
                "facts": [_fact_spec(f)[2] for f in req_facts],
            }
            g_fb = grade_answer(task, "```json\n" + json.dumps(with_forb) + "\n```", corpus_keys)
            if g_fb["verdict"] != "fail" or forb_files[0] not in g_fb["forbidden_hits"]:
                probs.append(f"synthetic forbidden file did not fail: {g_fb}")

        g_empty = grade_answer(task, "", corpus_keys)
        if g_empty["verdict"] != "fail" or g_empty["score"] != 0.0:
            probs.append(f"synthetic empty answer did not fail: {g_empty}")

        bad += bool(probs)
        task_bad += bool(probs)
        print(
            f"   {tid:36} {corp:12} {cat:14} {len(req_files):2d} {len(req_syms):2d} "
            f"{len(req_hops):2d} {len(req_facts):2d}  {'; '.join(probs) or 'ok'}"
        )

    print(f"\n   {len(tasks) - task_bad}/{len(tasks)} tasks check pass; "
          f"categories={dict(sorted(cat_counts.items()))}; corpora={dict(sorted(corp_counts.items()))}")
    if len(tasks) != 20:
        bad += 1
        print(f"   ERROR: expected 20 tasks, found {len(tasks)}")
    if any(cat_counts[c] != 5 for c in CATEGORIES):
        bad += 1
        print(f"   ERROR: expected 5 tasks per category, got {dict(cat_counts)}")
    if any(corp_counts[c] != 5 for c in corpora):
        bad += 1
        print(f"   ERROR: expected 5 tasks per corpus, got {dict(corp_counts)}")

    print("\n== subsets")
    task_by_id = {t["id"]: t for t in tasks}
    for sname, sids in subsets.items():
        unknown = [i for i in sids if i not in task_by_id]
        dups = [i for i, c in collections.Counter(sids).items() if c > 1]
        sprob = []
        if unknown:
            sprob.append(f"unknown: {unknown}")
        if dups:
            sprob.append(f"duplicates: {dups}")
        if sname == "smoke4":
            scats = {task_by_id[i]["category"] for i in sids if i in task_by_id}
            scorps = {task_by_id[i]["corpus"] for i in sids if i in task_by_id}
            if len(sids) != 4 or len(scats) != 4 or len(scorps) != 4:
                sprob.append(f"smoke4 must cover 4 corpora and 4 categories (got {len(scorps)} corpora, {len(scats)} categories)")
        bad += bool(sprob)
        print(f"   {sname:16} {len(sids)} tasks  {'; '.join(sprob) or 'ok'}")
    if "smoke4" not in subsets:
        bad += 1
        print("   ERROR: missing required subset 'smoke4'")

    print("\n== self-tests")
    st_failures = _run_self_tests()
    if st_failures:
        bad += len(st_failures)
        for msg in st_failures:
            print(f"   FAIL: {msg}")
    else:
        print("   grader, agent_env, check_tmp_space, report, regrade: ok")

    return 1 if bad else 0


# ---- regrade ($0) ----------------------------------------------------------

def cmd_regrade(args):
    out_dir = args.out
    if not os.path.isdir(out_dir):
        print(f"no runs in {out_dir}")
        return 1
    manifest = load_manifest()
    selected = _filter_tasks(
        manifest,
        getattr(args, "task", None),
        getattr(args, "subset", None),
        getattr(args, "category", None),
        getattr(args, "corpus", None),
    )
    task_by_id = {t["id"]: t for t in selected}
    entries = []
    for name in sorted(os.listdir(out_dir)):
        if not name.endswith(".json") or name == "summary.json":
            continue
        path = os.path.join(out_dir, name)
        with open(path, encoding="utf-8") as fh:
            run = json.load(fh)
        if isinstance(run, dict) and run.get("task") in task_by_id:
            entries.append((path, run))
    if not entries:
        print(f"no runs matching filters in {out_dir}")
        return 1

    needed_corpora = sorted({task_by_id[r["task"]]["corpus"] for _, r in entries})
    corpus_sets = {}
    for cname in needed_corpora:
        root = fetch(cname, manifest["corpora"][cname], args.cache)
        files, _ = scan_corpus(root)
        corpus_sets[cname] = set(files)

    changes = []
    regraded_runs = []
    for path, run in entries:
        task = task_by_id[run["task"]]
        if run.get("verdict") == "error" or "error" in run:
            regraded_runs.append(run)
            continue
        old_verdict = run.get("verdict")
        new_grade = grade_answer(task, run.get("answer"), corpus_sets[task["corpus"]])
        updated = dict(run)
        updated["grade"] = new_grade
        updated["verdict"] = new_grade["verdict"]
        if updated["verdict"] != old_verdict:
            changes.append((run["task"], run.get("arm", "?"), run.get("n", 1), old_verdict, updated["verdict"]))
        if args.write:
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(updated, fh, indent=1, ensure_ascii=False)
            os.replace(tmp, path)
        regraded_runs.append(updated)

    mode_label = "written" if args.write else "dry-run"
    print(f"== regrade ({len(regraded_runs)} runs, {len(changes)} verdict changes, {mode_label})")
    for tid, arm, n, old_v, new_v in changes:
        print(f"   {tid}.{arm}.{n}: {old_v} -> {new_v}")
    if not changes:
        print("   no verdict changes")
    print()

    report = build_report(regraded_runs, tasks_meta=manifest["tasks"], expected_tasks=len(task_by_id))
    print(format_report(report))
    json_out = getattr(args, "json", None)
    if json_out:
        out_path = os.path.abspath(json_out)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        tmp = out_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, out_path)
    return 0


# ---- CLI -------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    default_cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "spoor-bench")
    default_out = os.path.join(os.path.dirname(HERE), "evals", "results", "explore")

    c = sub.add_parser("check", help="verify corpora, tasks, grader, and self-tests ($0)")
    r = sub.add_parser("run", help="run paired stock vs spoor evaluation; spends tokens")
    p = sub.add_parser("report", help="summarize saved evaluation runs")
    rg = sub.add_parser("regrade", help="re-grade saved runs against current grader/manifest ($0)")

    r.add_argument("--model", required=True, help="model for claude --model")
    r.add_argument("--effort", default=None, help="optional effort level forwarded to claude --effort")
    r.add_argument("--max-usd", type=float, required=True, help="do not start runs that could exceed this total")
    r.add_argument("--run-usd", type=float, default=2.0, help="per-run budget cap (default 2)")
    r.add_argument("--runs", type=int, default=1, help="runs per task and arm (default 1)")
    r.add_argument("--arm", nargs="+", choices=("stock", "spoor"), default=["stock", "spoor"], help="default: stock spoor")
    r.add_argument("--jobs", type=int, default=3, help="concurrent runs (default 3)")
    r.add_argument("--timeout", type=int, default=1200, help="seconds per run (default 1200)")
    r.add_argument("--tmp", default=None, help="temporary directory for isolated run copies")
    r.add_argument("--keep", action="store_true", help="keep temporary run directories")
    r.add_argument("--claude", default="claude", help="Claude Code binary")
    r.add_argument("--spoor", default="spoor", help="spoor binary, for --arm spoor")

    p.add_argument("--json", default=None, metavar="OUT", help="write structured report JSON to OUT")
    rg.add_argument("--json", default=None, metavar="OUT", help="write regraded report JSON to OUT")
    rg.add_argument("--write", action="store_true", help="update saved JSON files atomically in place")

    for s in (c, r, rg):
        s.add_argument("--cache", default=default_cache, help=f"corpus archive cache directory (default {default_cache})")
    for s in (r, p, rg):
        s.add_argument("--out", default=default_out, help="results directory (default evals/results/explore)")
        s.add_argument("--task", nargs="+", metavar="ID", help="only these task IDs")
        s.add_argument("--subset", default=None, help="named subset from explore_tasks.json (e.g. smoke4)")
        s.add_argument("--category", nargs="+", choices=CATEGORIES, help="only these task categories")
        s.add_argument("--corpus", nargs="+", metavar="NAME", help="only these corpora")

    args = ap.parse_args()
    return {"check": cmd_check, "run": cmd_run, "report": cmd_report, "regrade": cmd_regrade}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
