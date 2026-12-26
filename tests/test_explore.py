#!/usr/bin/env python3
"""End-to-end tests for N4 (`spoor explore` and MCP `explore`).

Verifies single-call combination of definitions, callable callees, approximate
callers, and key references under the 1,000-token (4,000 B) default budget,
`spoor.explore/v1` JSON schema, exact omission accounting, ambiguity disclosure,
usage errors, exit-1 empty handling, daemon/disk/scan parity, 0-byte index
guardrail, live edits, and MCP `explore`.

Usage: python3 tests/test_explore.py [./spoor]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

SPOOR = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "./spoor")


def write(repo, rel, text):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def run_cli(args, env):
    return subprocess.run([SPOOR, *args], capture_output=True, text=True, env=env, timeout=60, check=False)


def dir_size(path):
    return sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(path) for f in fs)


def dir_entries(path):
    return {os.path.relpath(os.path.join(dp, f), path) for dp, _, fs in os.walk(path) for f in fs}


class McpClient:
    def __init__(self, env):
        self.proc = subprocess.Popen(
            [SPOOR, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env
        )
        self.rid = 0
        self.call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "spoor-explore-test", "version": "0"}})
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()

    def call(self, method, params):
        self.rid += 1
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.rid, "method": method, "params": params}) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        assert line, "MCP server closed unexpectedly"
        msg = json.loads(line)
        assert msg["id"] == self.rid, msg
        return msg

    def explore(self, **arguments):
        args = {"mode": "explore", **arguments}
        if "name" in args:
            args["target"] = args.pop("name")
        return self.call("tools/call", {"name": "graph", "arguments": args})["result"]

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=15)
        except Exception:
            self.proc.kill()


def populate_repo(repo):
    os.makedirs(os.path.join(repo, ".git"), exist_ok=True)
    # Django-like QuerySet with methods and 20 files referencing/calling it
    write(repo, "db/models/query.py", (
        "class QuerySet:\n"
        "    def filter(self, *args):\n"
        "        return self._clone()\n"
        "    def count(self):\n"
        "        return len(self)\n"
    ))
    for i in range(20):
        write(repo, f"db/consumers/c{i:02d}.py", (
            "from db.models.query import QuerySet\n"
            f"class Sub_{i:02d}(QuerySet):\n"
            f"    pass\n"
            f"def build_{i:02d}():\n"
            f"    return QuerySet()\n"
        ))
    # Function with callees, callers, imports, docs
    write(repo, "src/dates.py", (
        "from pkg.time import parse_datetime\n"
        "def parse_datetime(value):\n"
        "    m = datetime_re.match(value)\n"
        "    return get_fixed_timezone(m)\n"
        "def handler(raw):\n"
        "    return parse_datetime(raw)\n"
    ))
    write(repo, "README.md", "# Dates\nUse parse_datetime for ISO strings.\n")
    # Ambiguous symbol defined in 3 files
    write(repo, "src/a.py", "def save(x):\n    write_disk(x)\n")
    write(repo, "src/b.rs", "pub fn save(x: i32) { flush_buf(x); }\n")
    write(repo, "src/c.ts", "export function save(x: number) { return store(x); }\n")


def main():
    work = tempfile.mkdtemp(prefix="spoor-exp-")
    env = os.environ.copy()
    env["SPOOR_RUNTIME_DIR"] = os.path.join(work, "rt")
    env["SPOOR_CACHE_DIR"] = os.path.join(work, "cache")
    repo = os.path.join(work, "repo")
    populate_repo(repo)
    try:
        # 1. explore parse_datetime: defs + callees + callers + refs + ambiguity in one <=4000B call
        r = run_cli(["explore", "parse_datetime", repo], env)
        assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
        assert len(r.stdout.encode()) <= 4000, len(r.stdout.encode())
        for needle in ("explore parse_datetime:", "definitions:", "datetime_re.match", "get_fixed_timezone", "callers:", "handler", "references:", "README.md", "no type resolution"):
            assert needle in r.stdout, (needle, r.stdout)
        print("ok   spoor explore combines definitions, callees, callers, refs, and ambiguity in one call")

        # 2. explore QuerySet: <=4000B (<=4065B target), finds class QuerySet + >=3 files, declares omissions
        rq = run_cli(["explore", "QuerySet", repo], env)
        assert rq.returncode == 0, (rq.returncode, rq.stdout, rq.stderr)
        assert len(rq.stdout.encode()) <= 4000, len(rq.stdout.encode())
        assert "db/models/query.py" in rq.stdout and "class QuerySet" in rq.stdout, rq.stdout
        consumer_hits = sum(f"c{i:02d}.py" in rq.stdout for i in range(20))
        assert consumer_hits >= 3, (consumer_hits, rq.stdout)
        assert "omitted" in rq.stdout, rq.stdout
        print(f"ok   spoor explore QuerySet fits in {len(rq.stdout.encode())} B with {consumer_hits} consumer files and omission notice")

        # 3. JSON contract spoor.explore/v1 + exact accounting
        rqj = run_cli(["explore", "QuerySet", repo, "--json"], env)
        assert rqj.returncode == 0, (rqj.returncode, rqj.stdout, rqj.stderr)
        assert len(rqj.stdout.encode()) <= 4000, len(rqj.stdout.encode())
        doc = json.loads(rqj.stdout)
        assert doc["schema"] == "spoor.explore/v1" and doc["approximate"] is True, doc
        assert doc["usage"]["tokens"] <= 1000, doc["usage"]
        assert doc["truncated"] is True, doc
        assert len(doc["definitions"]) + doc["omitted"]["definitions"] == doc["summary"]["definitions"], doc
        assert len(doc["callers"]) + doc["omitted"]["callers"] == doc["summary"]["callers"], doc
        assert len(doc["references"]) + doc["omitted"]["references"] == doc["summary"]["other_references"], doc
        assert doc["shown_files"] + doc["omitted"]["files"] == doc["summary"]["total_files"], doc
        assert "freshness" in doc and "ambiguity" in doc, doc
        print("ok   spoor explore --json emits valid spoor.explore/v1 under 1000 tokens with exact counts")

        # 4. Ambiguous symbol
        rs = run_cli(["explore", "save", repo], env)
        assert rs.returncode == 0 and "save has 3 definitions across 3 files" in rs.stdout, rs.stdout
        print("ok   ambiguous symbol reports definition count across files")

        # 5. Empty symbol (exit 1) and usage errors (exit 2)
        re_empty = run_cli(["explore", "no_such_symbol_xyz", repo], env)
        assert re_empty.returncode == 1, re_empty.returncode
        for bad in (["explore"], ["explore", "a.*b", repo], ["explore", "save", repo, "--scan", "--index"], ["explore", "save", os.path.join(repo, "missing")]):
            rb = run_cli(bad, env)
            assert rb.returncode == 2, (bad, rb.returncode, rb.stdout, rb.stderr)
        print("ok   empty symbol exits 1 and usage errors exit 2")

        # 6. Index + daemon parity + 0-byte index guardrail + live edit
        assert run_cli(["index", "--local", repo], env).returncode == 0
        spoor_dir = os.path.join(repo, ".spoor")
        before_bytes, before_entries = dir_size(spoor_dir), dir_entries(spoor_dir)
        assert "sym.bgi" not in before_entries
        d_doc = json.loads(run_cli(["explore", "QuerySet", repo, "--json"], env).stdout)
        nd_doc = json.loads(run_cli(["explore", "QuerySet", repo, "--no-daemon", "--json"], env).stdout)
        sc_doc = json.loads(run_cli(["explore", "QuerySet", repo, "--scan", "--json"], env).stdout)
        assert d_doc["summary"] == nd_doc["summary"] == sc_doc["summary"]
        assert d_doc["freshness"]["index"] == "live", d_doc["freshness"]
        assert nd_doc["freshness"]["index"] != "live", nd_doc["freshness"]
        assert dir_size(spoor_dir) == before_bytes and dir_entries(spoor_dir) == before_entries

        write(repo, "db/live_qs.py", "def live_user():\n    return QuerySet()\n")
        deadline = time.monotonic() + 2.0
        live = json.loads(run_cli(["explore", "QuerySet", repo, "--budget", "0", "--json"], env).stdout)
        while not any(c["path"].endswith("live_qs.py") for c in live["callers"]) and time.monotonic() < deadline:
            time.sleep(0.05)
            live = json.loads(run_cli(["explore", "QuerySet", repo, "--budget", "0", "--json"], env).stdout)
        assert any(c["path"].endswith("live_qs.py") for c in live["callers"]), live["callers"]
        print("ok   daemon/disk/scan parity holds, index grows by 0 bytes, live edits are seen")

        # 7. MCP graph(mode='explore') end-to-end (indexed graph.bgi + live scan=True)
        mcp = McpClient(env)
        try:
            m1 = mcp.explore(name="QuerySet", path=repo)
            t1 = m1["content"][0]["text"]
            assert m1["isError"] is False and len(t1.encode()) <= 4000 and "QuerySet" in t1, m1
            m2 = mcp.explore(name="QuerySet", path=repo, json=True)
            d2 = json.loads(m2["content"][0]["text"])
            assert m2["isError"] is False and d2["schema"] == "spoor.graph/v1" and d2["mode"] == "explore", d2
            m2_live = mcp.explore(name="QuerySet", path=repo, scan=True, json=True)
            d2_live = json.loads(m2_live["content"][0]["text"])
            assert m2_live["isError"] is False and d2_live["schema"] == "spoor.explore/v1" and d2_live["usage"]["tokens"] <= 1000, d2_live
            m3 = mcp.explore(name="QuerySet", path=repo, scan=True, budget=0, json=True)
            d3 = json.loads(m3["content"][0]["text"])
            assert d3["truncated"] is False and d3["omitted"]["callers"] == 0, d3
            err = mcp.explore(path=repo)
            assert err["isError"] is True and err["content"][0]["text"].startswith("graph: "), err
        finally:
            mcp.close()
        print("ok   MCP explore respects 1000-token default budget, budget=0, json, and error handling")
        print("ALL EXPLORE TESTS PASSED")
    finally:
        run_cli(["daemon", "stop"], env)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
