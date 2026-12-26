#!/usr/bin/env python3
"""End-to-end tests for N3 (`spoor refs|callers|callees` and MCP `find_references`).

Verifies per-line classification (definition, call, reference, import, comment,
string, text), enclosing-function attribution, approximate callers/callees with
mandatory ambiguity disclosure, `spoor.refs/v1` JSON schema, token-budget
omission accounting, usage errors, daemon/disk/scan parity, the 0-byte index
guardrail, live edits via daemon, and MCP `find_references`.

Usage: python3 tests/test_refs.py [./spoor]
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
        self.call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "spoor-refs-test", "version": "0"}})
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

    def find_references(self, **arguments):
        args = dict(arguments)
        if "mode" not in args:
            args["mode"] = "refs"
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
    write(repo, "src/dates.py", (
        "from pkg.time import (\n"
        "    parse_datetime,\n"
        "    other_helper,\n"
        ")\n"
        "# parse_datetime handles ISO strings\n"
        'MSG = "parse_datetime failed"\n'
        "\n"
        "def parse_datetime(value):\n"
        "    if value is None:\n"
        "        return None\n"
        "    m = datetime_re.match(value)\n"
        "    return get_fixed_timezone(m)\n"
        "\n"
        "class ApiHandler:\n"
        "    def handle(self, raw):\n"
        "        return parse_datetime(raw)\n"
        "\n"
        "def register(cb):\n"
        "    cb(parse_datetime)\n"
        "\n"
        'BOOT = parse_datetime("2026-01-01")\n'
    ))
    write(repo, "tests/test_dates.py", (
        "from src.dates import parse_datetime\n"
        "def test_parse():\n"
        '    assert parse_datetime("2026-01-01")\n'
    ))
    write(repo, "README.md", "# Dates\nUse parse_datetime for ISO strings.\n")
    # Ambiguous symbol `save` defined in 3 files across languages
    write(repo, "src/a.py", "def save(x):\n    write_disk(x)\n    write_disk(x)\n")
    write(repo, "src/b.rs", "pub fn save(x: i32) { flush_buf(x); }\npub fn caller() { save(1); }\n")
    write(repo, "src/c.ts", "export function save(x: number) { return store(x); }\nexport function go() { save(2); }\n")
    write(repo, "src/d.blood", "namespace d\npub fn run() { save(1) }\n")
    # Many files calling `save` for budget truncation checks
    for i in range(25):
        write(repo, f"src/callers/c{i:02d}.py", f"def entry_{i:02d}():\n    return save({i})\n")
    # Undefined symbol only called
    write(repo, "src/ghost.py", "def use_ghost():\n    return never_defined()\n")


def main():
    work = tempfile.mkdtemp(prefix="spoor-refs-")
    env = os.environ.copy()
    env["SPOOR_RUNTIME_DIR"] = os.path.join(work, "rt")
    env["SPOOR_CACHE_DIR"] = os.path.join(work, "cache")
    repo = os.path.join(work, "repo")
    populate_repo(repo)
    try:
        # 1. spoor refs: classification, ranking, enclosing scope, ambiguity note
        r = run_cli(["refs", "parse_datetime", repo], env)
        assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
        assert r.stdout.startswith("references to parse_datetime: "), r.stdout
        assert "1 definition at" in r.stdout and "no type resolution" in r.stdout, r.stdout
        assert r.stdout.index("src/dates.py") < r.stdout.index("tests/test_dates.py") < r.stdout.index("README.md"), r.stdout
        assert "ApiHandler.handle" in r.stdout and "definition:" in r.stdout and "import:" in r.stdout, r.stdout

        rj = run_cli(["refs", "parse_datetime", repo, "--json", "--max-per-file", "0"], env)
        assert rj.returncode == 0, (rj.returncode, rj.stdout, rj.stderr)
        doc = json.loads(rj.stdout)
        assert doc["schema"] == "spoor.refs/v1" and doc["mode"] == "refs" and doc["approximate"] is True, doc
        assert doc["ambiguity"]["definitions"] == 1 and doc["ambiguity"]["definition_files"] == 1, doc["ambiguity"]
        assert doc["shown_references"] + doc["omitted_references"] == doc["total_references"], doc
        assert set(doc["kinds"].keys()) >= {"definition", "call", "reference", "import", "comment", "string", "text"}, doc["kinds"]
        by_base = {os.path.basename(f["path"]): f for f in doc["files"]}
        dates_kinds = {x["line"]: (x["kind"], x.get("in")) for x in by_base["dates.py"]["references"]}
        assert dates_kinds[2][0] == "import", dates_kinds
        assert dates_kinds[5][0] == "comment", dates_kinds
        assert dates_kinds[6][0] == "string", dates_kinds
        assert dates_kinds[8][0] == "definition", dates_kinds
        assert dates_kinds[16] == ("call", "ApiHandler.handle"), dates_kinds
        assert dates_kinds[19] == ("reference", "register"), dates_kinds
        assert dates_kinds[21][0] == "call" and dates_kinds[21][1] is None, dates_kinds
        assert by_base["README.md"]["references"][0]["kind"] == "text", by_base["README.md"]
        print("ok   spoor refs classifies all 7 kinds, ranks code before tests/prose, and attributes scopes")

        # 2. spoor callers: grouping and ambiguity for 0, 1, and 3 definitions
        rc = run_cli(["callers", "parse_datetime", repo, "--json"], env)
        assert rc.returncode == 0, (rc.returncode, rc.stdout, rc.stderr)
        cdoc = json.loads(rc.stdout)
        assert cdoc["schema"] == "spoor.refs/v1" and cdoc["mode"] == "callers" and cdoc["approximate"] is True, cdoc
        assert cdoc["other_references"] > 0 and cdoc["total_callers"] >= 3, cdoc
        assert cdoc["ambiguity"]["definitions"] == 1, cdoc["ambiguity"]

        rs = run_cli(["callers", "save", repo], env)
        assert rs.returncode == 0, (rs.returncode, rs.stdout, rs.stderr)
        assert "save has 3 definitions across 3 files" in rs.stdout, rs.stdout
        rg = run_cli(["callers", "never_defined", repo, "--json"], env)
        assert rg.returncode == 0, (rg.returncode, rg.stdout, rg.stderr)
        gdoc = json.loads(rg.stdout)
        assert gdoc["ambiguity"]["definitions"] == 0 and gdoc["total_callers"] == 1, gdoc
        print("ok   spoor callers groups by caller and discloses ambiguity for 0, 1, and 3 definitions")

        # 3. spoor callees: body callees with receiver qualifier & ambiguity
        re_p = run_cli(["callees", "parse_datetime", repo, "--json"], env)
        assert re_p.returncode == 0, (re_p.returncode, re_p.stdout, re_p.stderr)
        pdoc = json.loads(re_p.stdout)
        assert pdoc["schema"] == "spoor.refs/v1" and pdoc["mode"] == "callees" and pdoc["approximate"] is True, pdoc
        cal_names = [c["name"] for c in pdoc["files"][0]["definitions"][0]["callees"]]
        assert cal_names == ["datetime_re.match", "get_fixed_timezone"], cal_names

        re_s = run_cli(["callees", "save", repo, "--json"], env)
        assert re_s.returncode == 0, (re_s.returncode, re_s.stdout, re_s.stderr)
        sdoc = json.loads(re_s.stdout)
        assert sdoc["ambiguity"]["definitions"] == 3 and sdoc["total_definitions"] == 3, sdoc
        a_py = next(f for f in sdoc["files"] if f["path"].endswith("a.py"))
        assert a_py["definitions"][0]["callees"][0] == {"name": "write_disk", "line": 2, "count": 2}, a_py
        print("ok   spoor callees extracts qualified and repeated body callees with ambiguity disclosure")

        # 4. Token budget & omission counting (never silent)
        rb = run_cli(["callers", "save", repo, "--budget", "300", "--max-files", "0", "--json"], env)
        assert rb.returncode == 0, (rb.returncode, rb.stdout, rb.stderr)
        bdoc = json.loads(rb.stdout)
        assert bdoc["truncated"] is True and bdoc["omitted_callers"] > 0 and bdoc["omitted_files"] > 0, bdoc
        assert bdoc["shown_callers"] + bdoc["omitted_callers"] == bdoc["total_callers"], bdoc
        assert bdoc["usage"]["tokens"] <= 300, bdoc["usage"]
        print("ok   token budget truncates cleanly with exact shown + omitted counts")

        # 5. Usage errors (exit 2)
        for bad in (
            ["refs", "a.*b", repo],
            ["callers", "a/b", repo],
            ["callees", "save", repo, "--scan", "--index"],
            ["refs", "save", os.path.join(repo, "missing")],
        ):
            rr = run_cli(bad, env)
            assert rr.returncode == 2, (bad, rr.returncode, rr.stdout, rr.stderr)
        print("ok   usage errors exit 2")

        # 6. Index + daemon parity + 0-byte index guardrail + live edits
        ri = run_cli(["index", "--local", repo], env)
        assert ri.returncode == 0, (ri.returncode, ri.stdout, ri.stderr)
        spoor_dir = os.path.join(repo, ".spoor")
        before_bytes = dir_size(spoor_dir)
        before_entries = dir_entries(spoor_dir)
        assert "sym.bgi" not in before_entries, before_entries

        rd = json.loads(run_cli(["refs", "parse_datetime", repo, "--json", "--max-per-file", "0"], env).stdout)
        rnd = json.loads(run_cli(["refs", "parse_datetime", repo, "--no-daemon", "--json", "--max-per-file", "0"], env).stdout)
        rsc = json.loads(run_cli(["refs", "parse_datetime", repo, "--scan", "--json", "--max-per-file", "0"], env).stdout)
        assert rd["total_references"] == rnd["total_references"] == rsc["total_references"]
        assert rd["kinds"] == rnd["kinds"] == rsc["kinds"]
        assert rd["freshness"]["index"] == "live", rd["freshness"]
        assert rnd["freshness"]["index"] != "live", rnd["freshness"]
        assert dir_size(spoor_dir) == before_bytes and dir_entries(spoor_dir) == before_entries

        write(repo, "src/live.py", "def live_caller():\n    return parse_datetime('now')\n")
        deadline = time.monotonic() + 2.0
        rl = json.loads(run_cli(["callers", "parse_datetime", repo, "--json"], env).stdout)
        while not any(f["path"].endswith("live.py") for f in rl["files"]) and time.monotonic() < deadline:
            time.sleep(0.05)
            rl = json.loads(run_cli(["callers", "parse_datetime", repo, "--json"], env).stdout)
        assert any(f["path"].endswith("live.py") for f in rl["files"]), rl
        print("ok   daemon/disk/scan parity holds, index grows by 0 bytes, live edits are seen")

        # 7. MCP find_references end-to-end
        mcp = McpClient(env)
        try:
            m1 = mcp.find_references(name="parse_datetime", path=repo, json=True)
            assert m1["isError"] is False and json.loads(m1["content"][0]["text"])["mode"] == "refs", m1
            m2 = mcp.find_references(name="save", path=repo, mode="callers")
            assert m2["isError"] is False and "3 definitions across 3 files" in m2["content"][0]["text"], m2
            m3 = mcp.find_references(name="save", path=repo, mode="callees", json=True)
            assert m3["isError"] is False and json.loads(m3["content"][0]["text"])["mode"] == "callees", m3
            m4 = mcp.find_references(name="ApiHandler.handle", path=repo, mode="callees", json=True)
            assert m4["isError"] is False, m4
            m4doc = json.loads(m4["content"][0]["text"])
            assert m4doc["total_definitions"] == 1 and m4doc["files"][0]["definitions"][0]["in"] == "ApiHandler", m4doc
            assert [c["name"] for c in m4doc["files"][0]["definitions"][0]["callees"]] == ["parse_datetime"], m4doc
            m5 = mcp.find_references(name="ApiHandler.handle", path=repo, mode="refs", json=True)
            assert m5["isError"] is False and json.loads(m5["content"][0]["text"])["ambiguity"]["definitions"] == 1, m5
            m6 = mcp.find_references(name="NoSuch.handle", path=repo, mode="callees", json=True)
            assert m6["isError"] is False and json.loads(m6["content"][0]["text"])["total_definitions"] == 0, m6
            # Session memory: edit live.py and verify refs reports changed since it was sent.
            time.sleep(0.05)
            ms1 = mcp.find_references(name="parse_datetime", path=repo, session="refs-sess", json=True)
            assert ms1["isError"] is False, ms1
            write(repo, "src/live.py", "def live_caller():\n    return parse_datetime('later')\n")
            time.sleep(0.1)
            ms2 = mcp.find_references(name="parse_datetime", path=repo, session="refs-sess")
            assert ms2["isError"] is False and "changed since it was sent" in "\n".join(c["text"] for c in ms2["content"]), ms2
            for bad in ({}, {"name": "save", "path": repo, "mode": "bogus"}, {"name": "save", "path": repo, "scan": True, "index": True}):
                err = mcp.find_references(**bad)
                assert err["isError"] is True and err["content"][0]["text"].startswith("graph: "), (bad, err)
        finally:
            mcp.close()
        print("ok   MCP find_references supports refs, callers, callees, session memory, and error handling")
        print("ALL REF TESTS PASSED")
    finally:
        run_cli(["daemon", "stop"], env)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
