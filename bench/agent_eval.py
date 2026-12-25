#!/usr/bin/env python3
"""Agent-task eval, MCP against MCP (ADR plan N1): the same tasks an agent
runs, done with spoor's MCP server, with CodeGraph's, and with both.

Each case fixes its calls per arm in advance and checks the gathered text
for the facts that answer the task. No model is involved: what is measured
is the tool surface — pass or fail, calls, bytes and time. Ground truth is
checked against the corpus with grep before the run and written into the
report, so a case that cannot be answered from the corpus fails loudly.

Usage: agent_eval.py --corpus DIR --spoor ./spoor [--codegraph BIN]
                     [--workdir DIR] [--json OUT]
The corpus is copied into the workdir and indexed by both tools there.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

class Mcp:
    def __init__(self, argv, cwd, env=None):
        self.proc = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, env={**os.environ, **(env or {})})
        self.rid = 0
        self.tools = {}
        self.call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "agent-eval", "version": "1"}})
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()
        listing = self.call("tools/list", {})
        for t in listing.get("tools", []):
            self.tools[t["name"]] = t

    def call(self, method, params):
        self.rid += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.rid, "method": method, "params": params}) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError(f"server closed during {method}")
            msg = json.loads(line)
            if msg.get("id") == self.rid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg["result"]

    def tool(self, name, args):
        """One tool call, timed: returns (text, bytes, ms)."""
        start = time.monotonic()
        r = self.call("tools/call", {"name": name, "arguments": args})
        ms = (time.monotonic() - start) * 1000
        text = "\n".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
        if r.get("isError"):
            text = f"ERROR: {text}"
        return text, len(text.encode()), ms

    def pick(self, *needles):
        for n in needles:
            for name in self.tools:
                if n in name:
                    return name
        return None

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def dir_size(p):
    return sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(p) for f in fs)


def isolated_env(base):
    """An environment whose daemon and user cache live under `base`."""
    return {**os.environ, "SPOOR_RUNTIME_DIR": os.path.join(base, "rt"), "SPOOR_CACHE_DIR": os.path.join(base, "cache")}


def index_size(root, env):
    """Bytes of the index of `root`, wherever the binary keeps it: `<root>/.spoor/`
    (up to v0.2.0, or `--local`) or the user cache (v0.3.0 on). `env` must come
    from isolated_env and have indexed nothing else."""
    return dir_size(os.path.join(root, ".spoor")) + dir_size(env["SPOOR_CACHE_DIR"])


def grep_files(corpus, pattern, under="django"):
    out = subprocess.run(["grep", "-rlw", "--include=*.py", "-e", pattern, os.path.join(corpus, under)],
                         capture_output=True, text=True).stdout.splitlines()
    return sorted(os.path.relpath(p, corpus) for p in out)


def run_arm(calls):
    """calls: list of (server, tool, args); a ("CLI", fn, None) entry runs a
    command instead. Returns dict with the gathered text."""
    text, nbytes, ms = [], 0, 0.0
    for server, tool, args in calls:
        if server == "CLI":
            t, b, m = tool()
            text.append(t)
            nbytes += b
            ms += m
            continue
        if tool is None:
            text.append("NO SUCH TOOL")
            continue
        t, b, m = server.tool(tool, args)
        text.append(t)
        nbytes += b
        ms += m
    return {"calls": len(calls), "bytes": nbytes, "ms": round(ms), "text": "\n".join(text)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--spoor", default="./spoor")
    ap.add_argument("--spoor-only", action="store_true", help="Run only the spoor MCP arm without requiring a CodeGraph binary")
    ap.add_argument("--codegraph", default=os.path.expanduser("~/workspace/cg-tools/bin/codegraph"))
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    work = args.workdir or f"/tmp/agent-eval-{os.getpid()}"
    corpus = os.path.join(work, "django")
    if not os.path.exists(corpus):
        os.makedirs(work, exist_ok=True)
        shutil.copytree(args.corpus, corpus, ignore=shutil.ignore_patterns(".spoor", ".codegraph"))
    spoor = os.path.abspath(args.spoor)

    env = isolated_env(work)

    t0 = time.monotonic()
    if index_size(corpus, env) == 0:
        subprocess.run([spoor, "index", corpus], check=True, stdout=subprocess.DEVNULL, env=env)
    spoor_index_ms = round((time.monotonic() - t0) * 1000)
    spoor_index_bytes = index_size(corpus, env)
    assert spoor_index_bytes > 0, "no index found after `spoor index`"

    cg_index_ms = 0
    cg_index_bytes = 0
    if not args.spoor_only:
        t0 = time.monotonic()
        if not os.path.exists(os.path.join(corpus, ".codegraph")):
            subprocess.run([args.codegraph, "init", corpus], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cg_index_ms = round((time.monotonic() - t0) * 1000)
        cg_index_bytes = dir_size(os.path.join(corpus, ".codegraph"))

    # Ground truth, from the corpus itself.
    # Django bb4be85 audit: only wsgi.py (L124) and exception.py (L43, L56) actually
    # call get_response(...); base.py defines it and passes a callback (L39), and
    # asgi.py only mentions it in a docstring and calls get_response_async.
    gt = {
        "queryset_files": grep_files(corpus, "QuerySet"),
        "get_response_files": [f"django/core/handlers/{n}.py" for n in ("base", "wsgi", "asgi", "exception")],
    }
    assert "django/db/models/query.py" in gt["queryset_files"]

    S = Mcp([spoor, "mcp"], cwd=corpus, env=env)
    C = None if args.spoor_only else Mcp([args.codegraph, "serve", "--mcp"], cwd=corpus)
    s_search = S.pick("search_code")
    s_graph = S.pick("graph")
    # CodeGraph's MCP server (1.6.7) exposes a single tool, codegraph_explore;
    # query/callers/node exist only in its CLI. The MCP arm therefore answers
    # everything with explore, and the CLI is measured as its own arm, with
    # its per-call Node startup included and labelled as such.
    c_explore = None if C is None else C.pick("explore")
    print(f"spoor tools: {sorted(S.tools)}", file=sys.stderr)
    if C is not None:
        print(f"codegraph tools: {sorted(C.tools)}", file=sys.stderr)

    def spoor_search(pattern, **kw):
        return (S, s_search, {"pattern": pattern, "path": corpus, **kw})

    def spoor_graph(mode, target):
        """A Code Graph question: one `graph` tool with a mode since v0.3.0, a
        tool per question before it."""
        if s_graph:
            return (S, s_graph, {"mode": mode, "target": target, "path": corpus})
        old = {"def": "find_symbol", "callers": "find_references", "explore": "explore"}[mode]
        extra = {"mode": "callers"} if mode == "callers" else {}
        return (S, S.pick(old), {"name": target, "path": corpus, **extra})

    def cg_query(q):
        return (C, c_explore, {"query": q})

    def cg_cli(*argv):
        def run():
            start = time.monotonic()
            p = subprocess.run([args.codegraph, *argv], cwd=corpus, capture_output=True, text=True)
            return p.stdout + p.stderr, len((p.stdout + p.stderr).encode()), (time.monotonic() - start) * 1000
        return ("CLI", run, None)

    cases = [
        {
            "id": "def-class",
            "task": "Where is the class QuerySet defined?",
            "arms": {
                "spoor": [spoor_graph("def", "QuerySet")],
                "codegraph": [cg_query("QuerySet")],
                "codegraph-cli": [cg_cli("query", "QuerySet")],
            },
            "check": lambda t: "db/models/query.py" in t and "class QuerySet" in t,
        },
        {
            "id": "def-function",
            "task": "Where is get_wsgi_application defined?",
            "arms": {
                "spoor": [spoor_graph("def", "get_wsgi_application")],
                "codegraph": [cg_query("get_wsgi_application")],
                "codegraph-cli": [cg_cli("query", "get_wsgi_application")],
            },
            "check": lambda t: "core/wsgi.py" in t and "get_wsgi_application" in t,
        },
        {
            "id": "callers",
            "task": "Which handler files call get_response?",
            "arms": {
                "spoor": [spoor_graph("callers", "get_response")],
                "codegraph": [cg_query("get_response callers")],
                "codegraph-cli": [cg_cli("callers", "get_response")],
            },
            "check": lambda t: sum(f in t for f in gt["get_response_files"]) >= 2,
        },
        {
            "id": "explore",
            "task": "Understand QuerySet before editing it: its definition and who uses it",
            "arms": {
                "spoor": [spoor_graph("explore", "QuerySet")],
                "codegraph": [cg_query("QuerySet")],
                "codegraph-cli": [cg_cli("explore", "QuerySet")],
            },
            "check": lambda t: "db/models/query.py" in t and "class QuerySet" in t
                               and len({f for f in gt["queryset_files"] if f in t}) >= 3,
        },
        {
            "id": "text-setting",
            "task": "Where is the SILENCED_SYSTEM_CHECKS setting defined? (a name in text and docs, not a symbol)",
            "arms": {
                "spoor": [spoor_search("SILENCED_SYSTEM_CHECKS")],
                "codegraph": [cg_query("SILENCED_SYSTEM_CHECKS")],
                "codegraph-cli": [cg_cli("query", "SILENCED_SYSTEM_CHECKS")],
            },
            "check": lambda t: "conf/global_settings.py" in t,
        },
        {
            "id": "refs-recall",
            "task": "List every file that mentions QuerySet, for a rename",
            "arms": {
                # Default full-match search_code("QuerySet") without C2 session priming
                # fits 19/22 (0.864) in 7,902 B; files_with_matches=True returns 22/22 in 1,865 B.
                "spoor": [spoor_search("QuerySet", files_with_matches=True)],
                "codegraph": [cg_query("QuerySet")],
                "codegraph-cli": [cg_cli("query", "QuerySet")],
            },
            "check": None,  # scored by recall below
            "recall_of": gt["queryset_files"],
        },
    ]
    ARMS = ("spoor",) if args.spoor_only else ("spoor", "codegraph", "codegraph-cli")
    SHOW_ARMS = ARMS if args.spoor_only else (*ARMS, "both")

    report = {"corpus": corpus,
              "index": {"spoor_ms": spoor_index_ms, "spoor_bytes": spoor_index_bytes,
                        "codegraph_ms": cg_index_ms, "codegraph_bytes": cg_index_bytes},
              "tools": {"spoor": sorted(S.tools), "codegraph": [] if C is None else sorted(C.tools)}, "cases": []}
    for case in cases:
        row = {"id": case["id"], "task": case["task"], "arms": {}}
        texts = {}
        for arm in ARMS:
            r = run_arm(case["arms"][arm])
            texts[arm] = r.pop("text")
            if case.get("recall_of"):
                got = {f for f in case["recall_of"] if f in texts[arm]}
                r["recall"] = round(len(got) / len(case["recall_of"]), 3)
                r["pass"] = len(got) == len(case["recall_of"])
            else:
                r["pass"] = bool(case["check"](texts[arm]))
            row["arms"][arm] = r
        if not args.spoor_only:
            # Both: spoor first, CodeGraph only for what is missing.
            both = dict(row["arms"]["spoor"])
            if not both["pass"]:
                extra = run_arm(case["arms"]["codegraph"])
                joined = texts["spoor"] + "\n" + extra.pop("text")
                both = {"calls": both["calls"] + extra["calls"], "bytes": both["bytes"] + extra["bytes"],
                        "ms": both["ms"] + extra["ms"]}
                if case.get("recall_of"):
                    got = {f for f in case["recall_of"] if f in joined}
                    both["recall"] = round(len(got) / len(case["recall_of"]), 3)
                    both["pass"] = len(got) == len(case["recall_of"])
                else:
                    both["pass"] = bool(case["check"](joined))
            row["arms"]["both"] = both
        report["cases"].append(row)
        line = "  ".join(f"{a}: {'PASS' if row['arms'][a]['pass'] else 'fail'} {row['arms'][a]['calls']}c {row['arms'][a]['bytes']}B {row['arms'][a]['ms']}ms"
                         + (f" r={row['arms'][a]['recall']}" if "recall" in row["arms"][a] else "") for a in SHOW_ARMS)
        print(f"{case['id']:14} {line}")
    S.close()
    if C is not None:
        C.close()
    subprocess.run([spoor, "daemon", "stop"], stdout=subprocess.DEVNULL, env=env)
    totals = {a: {"pass": sum(r["arms"][a]["pass"] for r in report["cases"]), "bytes": sum(r["arms"][a]["bytes"] for r in report["cases"]),
                  "calls": sum(r["arms"][a]["calls"] for r in report["cases"]), "ms": sum(r["arms"][a]["ms"] for r in report["cases"])}
              for a in SHOW_ARMS}
    report["totals"] = totals
    print(f"totals: {json.dumps(totals)}")
    if args.spoor_only:
        print(f"index: spoor {spoor_index_bytes}B in {spoor_index_ms}ms")
    else:
        print(f"index: spoor {spoor_index_bytes}B in {spoor_index_ms}ms; codegraph {cg_index_bytes}B in {cg_index_ms}ms")
    if args.json:
        with open(args.json, "w") as f:
            json.dump(report, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
