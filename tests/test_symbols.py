#!/usr/bin/env python3
"""End-to-end tests for N2 (`spoor def` and MCP `find_symbol` + outline).

Verifies Tier 1 & Tier 2 symbol detection, prose/data exclusion, `spoor.symbols/v1`
JSON schema, outline pagination with cursors, mentions-without-definition,
near-miss suggestions, usage errors, daemon/disk/scan parity, the 0-byte index
guardrail, live edits via daemon, and the MCP `find_symbol` tool.

Usage: python3 tests/test_symbols.py [./spoor]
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


def run_cli(args, env, cwd=None):
    return subprocess.run(
        [SPOOR, *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=cwd,
        timeout=60,
        check=False,
    )


def dir_size(path):
    total = 0
    for dp, _, fs in os.walk(path):
        for f in fs:
            total += os.path.getsize(os.path.join(dp, f))
    return total


def dir_entries(path):
    entries = set()
    for dp, _, fs in os.walk(path):
        for f in fs:
            entries.add(os.path.relpath(os.path.join(dp, f), path))
    return entries


def def_tuples(doc):
    out = set()
    for f in doc["files"]:
        for d in f["definitions"]:
            out.add((os.path.basename(f["path"]), d["line"], d["kind"], d.get("name", doc.get("name", ""))))
    return out


class McpClient:
    def __init__(self, env):
        self.proc = subprocess.Popen(
            [SPOOR, "mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        self.rid = 0
        self.call("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "spoor-symbols-test", "version": "0"},
        })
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

    def find_symbol(self, **arguments):
        args = {"mode": "def", **arguments}
        if "name" in args:
            args["target"] = args.pop("name")
        msg = self.call("tools/call", {"name": "graph", "arguments": args})
        return msg["result"]

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=15)
        except Exception:
            self.proc.kill()


def populate_repo(repo):
    os.makedirs(os.path.join(repo, ".git"), exist_ok=True)
    # Tier 1: Python
    write(repo, "shop.py", (
        "LIMIT = 3\n"
        "# def pay(): pass\n"
        "\"\"\"def pay(): pass\"\"\"\n"
        "class Shop:\n"
        "    def pay(self, amount):\n"
        "        return amount\n"
        "def pay(amount):\n"
        "    return Shop().pay(amount)\n"
        "def get_response(req):\n"
        "    return only_called(req)\n"
    ))
    # Tier 1: Go
    write(repo, "shop.go", (
        "package shop\n"
        "type Order struct { Total int }\n"
        "func (o Order) Pay() int { return o.Total }\n"
        "func New() Order { return Order{} }\n"
        "// func pay() {}\n"
    ))
    # Tier 1: Rust
    write(repo, "lib.rs", (
        "pub struct Order { total: i32 }\n"
        "impl Order {\n"
        "    pub fn pay(&self) -> i32 { self.total }\n"
        "}\n"
        "fn use_it() { only_called(); }\n"
    ))
    # Tier 1: TypeScript
    write(repo, "app.ts", (
        "export class Service {\n"
        "  pay(x: number): number { return x; }\n"
        "}\n"
        "// function pay() {}\n"
    ))
    # Tier 1: Ruby
    write(repo, "shop.rb", (
        "class Cart\n"
        "  def pay(total)\n"
        "    total\n"
        "  end\n"
        "end\n"
    ))
    # Tier 1: PHP
    write(repo, "shop.php", (
        "<?php\n"
        "class Billing {\n"
        "    public function pay($n) { return $n; }\n"
        "}\n"
    ))
    # Tier 1: Kotlin
    write(repo, "Shop.kt", (
        "class Shop {\n"
        "    fun pay(n: Int): Int = n\n"
        "}\n"
    ))
    # Tier 1: Swift
    write(repo, "Shop.swift", (
        "struct Shop {\n"
        "    func pay(_ n: Int) -> Int { return n }\n"
        "}\n"
    ))
    # Tier 1: Blood
    write(repo, "mod.blood", (
        "namespace demo\n"
        "pub fn pay(n: u64) -> u64 { n }\n"
    ))
    # Tier 1: Java
    write(repo, "Worker.java", (
        "package demo;\n"
        "import static demo.Util.helper;\n"
        "public final class Worker extends Base implements Runnable {\n"
        "    public static final int LIMIT = 10;\n"
        "    public Worker() {}\n"
        "    public void pay(int n) { helper(n); }\n"
        "    // public void pay() {}\n"
        "}\n"
    ))
    # Tier 2: Perl (low confidence)
    write(repo, "run.pl", "sub pay {\n    return 1;\n}\n")
    # Tier 1: Shell
    write(repo, "run.sh", (
        "#!/bin/sh\n"
        "pay() {\n"
        "    echo pay\n"
        "}\n"
    ))
    # Prose and data files mentioning `pay`
    write(repo, "README.md", "# pay\ndef pay():\nfn pay() {}\n")
    write(repo, "data.json", '{"def pay": "class pay"}\n')
    # Mentions-only file
    write(repo, "caller.py", "import only_called\nres = only_called()\n")
    # Many definitions for outline pagination
    many = "".join(f"def helper_{i:02d}(x):\n    return x + {i}\n" for i in range(40))
    write(repo, "many.py", many)


def main():
    work = tempfile.mkdtemp(prefix="spoor-sym-")
    env = os.environ.copy()
    env["SPOOR_RUNTIME_DIR"] = os.path.join(work, "rt")
    env["SPOOR_CACHE_DIR"] = os.path.join(work, "cache")
    repo = os.path.join(work, "repo")
    populate_repo(repo)
    try:
        # 1. Text lookup across Tier 1 + Tier 2, excluding comments/strings/prose
        r = run_cli(["def", "pay", repo], env)
        assert r.returncode == 0, (r.returncode, r.stdout, r.stderr)
        out = r.stdout
        assert out.startswith("definitions of pay: "), out
        assert "method in Shop" in out, out
        assert "method in Order" in out, out
        assert "method in Service" in out, out
        assert "method in Cart" in out, out
        assert "method in Billing" in out, out
        assert "method in Worker" in out, out
        assert "run.sh" in out and "run.pl" in out and "(low confidence)" in out, out
        assert "README.md" not in out and "data.json" not in out, out
        assert "# def pay()" not in out and '"""def pay()' not in out, out
        print("ok   spoor def finds Tier 1 + Tier 2 definitions and excludes prose/comments/strings")

        # 2. JSON contract spoor.symbols/v1
        rj = run_cli(["def", "pay", repo, "--json"], env)
        assert rj.returncode == 0, (rj.returncode, rj.stdout, rj.stderr)
        doc = json.loads(rj.stdout)
        assert doc["schema"] == "spoor.symbols/v1", doc
        assert doc["name"] == "pay", doc
        assert doc["total_definitions"] == 12, doc  # 2 py + 1 rs + 1 ts + 1 rb + 1 php + 1 kt + 1 swift + 1 blood + 1 java + 1 sh + 1 pl
        assert doc["total_files"] == 11, doc
        assert doc["shown_definitions"] == 12 and doc["omitted_definitions"] == 0 and doc["truncated"] is False, doc
        assert isinstance(doc["kinds"], dict) and doc["kinds"].get("method", 0) >= 7, doc
        assert "usage" in doc and "freshness" in doc, doc
        by_base = {os.path.basename(f["path"]): f for f in doc["files"]}
        assert by_base["run.pl"]["definitions"][0].get("confidence") == "low", by_base["run.pl"]
        assert "confidence" not in by_base["run.sh"]["definitions"][0], by_base["run.sh"]
        assert "confidence" not in by_base["Worker.java"]["definitions"][0], by_base["Worker.java"]
        assert by_base["Worker.java"]["definitions"][0].get("in") == "Worker", by_base["Worker.java"]
        assert "confidence" not in by_base["shop.py"]["definitions"][0], by_base["shop.py"]
        assert "README.md" not in by_base and "data.json" not in by_base, by_base.keys()
        rw = run_cli(["def", "Worker", repo, "--json"], env)
        assert rw.returncode == 0, (rw.returncode, rw.stdout, rw.stderr)
        wdoc = json.loads(rw.stdout)
        assert wdoc["total_definitions"] == 2 and all("confidence" not in d for d in wdoc["files"][0]["definitions"]), wdoc
        rq = run_cli(["def", "Worker.pay", repo, "--json"], env)
        assert rq.returncode == 0, (rq.returncode, rq.stdout, rq.stderr)
        qdoc = json.loads(rq.stdout)
        assert qdoc["total_definitions"] == 1 and os.path.basename(qdoc["files"][0]["path"]) == "Worker.java", qdoc
        assert qdoc["files"][0]["definitions"][0].get("in") == "Worker", qdoc
        print("ok   qualified Type.method lookup narrows def to enclosing type")
        worker_java = os.path.join(repo, "Worker.java")
        rjo = run_cli(["def", "--outline", worker_java, "--json"], env)
        assert rjo.returncode == 0, (rjo.returncode, rjo.stdout, rjo.stderr)
        jodoc = json.loads(rjo.stdout)
        jdefs = [(d["name"], d["kind"], d.get("in", "")) for d in jodoc["files"][0]["definitions"]]
        assert jdefs == [
            ("Worker", "class", ""),
            ("LIMIT", "constant", "Worker"),
            ("Worker", "method", "Worker"),
            ("pay", "method", "Worker"),
        ], jdefs
        rjr = run_cli(["refs", "pay", worker_java, "--json"], env)
        assert rjr.returncode == 0, (rjr.returncode, rjr.stdout, rjr.stderr)
        jrdoc = json.loads(rjr.stdout)
        j_refs = {x["line"]: (x["kind"], x.get("in", "")) for x in jrdoc["files"][0]["references"]}
        assert j_refs == {6: ("definition", "Worker"), 7: ("comment", "Worker")}, jrdoc
        print("ok   spoor def --json emits valid spoor.symbols/v1 with Java Tier-1 and low-confidence Tier-2 marks")

        # 3. Outline (text, JSON, and cursor pagination)
        shop_py = os.path.join(repo, "shop.py")
        ro = run_cli(["def", "--outline", shop_py], env)
        assert ro.returncode == 0, (ro.returncode, ro.stdout, ro.stderr)
        assert "definitions: 5 in 1 files" in ro.stdout, ro.stdout
        assert "LIMIT" in ro.stdout and "Shop" in ro.stdout and "get_response" in ro.stdout, ro.stdout

        roj = run_cli(["def", "--outline", shop_py, "--json"], env)
        assert roj.returncode == 0, (roj.returncode, roj.stdout, roj.stderr)
        odoc = json.loads(roj.stdout)
        assert odoc["schema"] == "spoor.symbols/v1" and odoc["outline"] is True, odoc
        names = [d["name"] for d in odoc["files"][0]["definitions"]]
        assert names == ["LIMIT", "Shop", "pay", "pay", "get_response"], names

        many_py = os.path.join(repo, "many.py")
        seen_names = []
        cursor = None
        pages = 0
        while True:
            args = ["def", "--outline", many_py, "--budget", "350", "--json"]
            if cursor:
                args += ["--cursor", cursor]
            rp = run_cli(args, env)
            assert rp.returncode == 0, (rp.returncode, rp.stdout, rp.stderr)
            pdoc = json.loads(rp.stdout)
            pages += 1
            assert pdoc["total_definitions"] == 40, pdoc
            earlier = pdoc.get("earlier_definitions", 0)
            assert pdoc["shown_definitions"] + pdoc["omitted_definitions"] + earlier == pdoc["total_definitions"], pdoc
            for f in pdoc["files"]:
                for d in f["definitions"]:
                    seen_names.append(d["name"])
            cursor = pdoc.get("next")
            if not cursor:
                break
            assert pages < 20, "cursor pagination did not advance"
        assert pages >= 2, f"expected pagination across multiple pages, got {pages}"
        assert seen_names == [f"helper_{i:02d}" for i in range(40)], seen_names
        print("ok   spoor def --outline lists definitions in order and paginates cleanly with cursors")

        # 4. Mentions without definition
        rm = run_cli(["def", "only_called", repo], env)
        assert rm.returncode == 1, (rm.returncode, rm.stdout, rm.stderr)
        assert "is in 3 files, but no definition" in rm.stderr, rm.stderr
        rmj = run_cli(["def", "only_called", repo, "--json"], env)
        assert rmj.returncode == 1, (rmj.returncode, rmj.stdout, rmj.stderr)
        mdoc = json.loads(rmj.stdout)
        assert mdoc["total_definitions"] == 0 and mdoc["mentions"]["files"] == 3, mdoc
        print("ok   mentions-only symbol exits 1 and reports mention count")

        # 5. Near-miss suggestion
        rn = run_cli(["def", "get_responce", repo], env)
        assert rn.returncode == 1, (rn.returncode, rn.stdout, rn.stderr)
        assert "did you mean:" in rn.stderr and "get_response" in rn.stderr, rn.stderr
        rnj = run_cli(["def", "get_responce", repo, "--json"], env)
        assert rnj.returncode == 1, (rnj.returncode, rnj.stdout, rnj.stderr)
        ndoc = json.loads(rnj.stdout)
        assert any(s["name"] == "get_response" for s in ndoc.get("suggestions", [])), ndoc
        print("ok   near-miss symbol suggests matching defined name")

        # 6. Usage errors (exit 2)
        for bad in (
            ["def", "a.*b", repo],
            ["def", "a/b", repo],
            ["def", "pay", repo, "--scan", "--index"],
            ["def", "--outline", repo],
            ["def", "pay", os.path.join(repo, "missing-dir")],
        ):
            rb = run_cli(bad, env)
            assert rb.returncode == 2, (bad, rb.returncode, rb.stdout, rb.stderr)
        print("ok   usage errors exit 2")

        # 7. Index + daemon parity + 0-byte index guardrail + live edit freshness
        ri = run_cli(["index", "--local", repo], env)
        assert ri.returncode == 0, (ri.returncode, ri.stdout, ri.stderr)
        spoor_dir = os.path.join(repo, ".spoor")
        before_bytes = dir_size(spoor_dir)
        before_entries = dir_entries(spoor_dir)
        assert "sym.bgi" not in before_entries, before_entries

        rd = run_cli(["def", "pay", repo, "--json"], env)
        rnd = run_cli(["def", "pay", repo, "--no-daemon", "--json"], env)
        rs = run_cli(["def", "pay", repo, "--scan", "--json"], env)
        assert rd.returncode == 0 and rnd.returncode == 0 and rs.returncode == 0
        ddoc, nddoc, sdoc = json.loads(rd.stdout), json.loads(rnd.stdout), json.loads(rs.stdout)
        assert ddoc["total_definitions"] == nddoc["total_definitions"] == sdoc["total_definitions"] == 12
        assert def_tuples(ddoc) == def_tuples(nddoc) == def_tuples(sdoc)
        assert ddoc["freshness"]["index"] == "live", ddoc["freshness"]
        assert nddoc["freshness"]["index"] != "live", nddoc["freshness"]

        after_bytes = dir_size(spoor_dir)
        after_entries = dir_entries(spoor_dir)
        assert after_bytes == before_bytes, (before_bytes, after_bytes)
        assert after_entries == before_entries and "sym.bgi" not in after_entries, (before_entries, after_entries)

        write(repo, "fresh_mod.py", "def fresh_sym():\n    return 42\n")
        deadline = time.monotonic() + 2.0
        rf = run_cli(["def", "fresh_sym", repo, "--json"], env)
        while rf.returncode != 0 and time.monotonic() < deadline:
            time.sleep(0.05)
            rf = run_cli(["def", "fresh_sym", repo, "--json"], env)
        assert rf.returncode == 0, (rf.returncode, rf.stdout, rf.stderr)
        fdoc = json.loads(rf.stdout)
        assert fdoc["total_definitions"] == 1 and os.path.basename(fdoc["files"][0]["path"]) == "fresh_mod.py", fdoc
        print("ok   daemon/disk/scan parity holds, index grows by 0 bytes, live edits are seen")

        # 8. MCP find_symbol end-to-end
        mcp = McpClient(env)
        try:
            res = mcp.find_symbol(name="pay", path=repo)
            assert res["isError"] is False and "definitions of pay: 12" in res["content"][0]["text"], res
            res_j = mcp.find_symbol(name="pay", path=repo, json=True)
            assert res_j["isError"] is False and json.loads(res_j["content"][0]["text"])["total_definitions"] == 12, res_j

            out_j = mcp.find_symbol(outline=True, path=shop_py, json=True)
            assert out_j["isError"] is False
            od = json.loads(out_j["content"][0]["text"])
            assert od["outline"] is True and [d["name"] for d in od["files"][0]["definitions"]] == ["LIMIT", "Shop", "pay", "pay", "get_response"], od

            page1 = json.loads(mcp.find_symbol(outline=True, path=many_py, budget=350, json=True)["content"][0]["text"])
            assert page1["truncated"] is True and page1.get("next"), page1
            page2 = json.loads(mcp.find_symbol(outline=True, path=many_py, budget=350, cursor=page1["next"], json=True)["content"][0]["text"])
            assert page2["earlier_definitions"] == page1["shown_definitions"], (page1, page2)

            ment = mcp.find_symbol(name="only_called", path=repo, json=True)
            assert ment["isError"] is False and json.loads(ment["content"][0]["text"])["mentions"]["files"] == 3, ment

            miss = mcp.find_symbol(name="get_responce", path=repo, json=True)
            assert miss["isError"] is False and any(s["name"] == "get_response" for s in json.loads(miss["content"][0]["text"]).get("suggestions", [])), miss

            # Session memory: repeat def call sees unchanged in_context, edit triggers changed_since_sent.
            time.sleep(0.05)
            d_s1 = json.loads(mcp.find_symbol(name="fresh_sym", path=repo, session="sym-sess", json=True)["content"][0]["text"])
            assert d_s1["freshness"]["index"] == "live" and d_s1["total_definitions"] == 1, d_s1
            d_s2 = mcp.find_symbol(name="fresh_sym", path=repo, session="sym-sess")
            d_s2_text = "\n".join(c["text"] for c in d_s2["content"])
            assert d_s2["isError"] is False and "[in context:" in d_s2_text and "unchanged" in d_s2_text, d_s2
            write(repo, "fresh_mod.py", "def fresh_sym():\n    return 99\n")
            time.sleep(0.1)
            d_s3 = mcp.find_symbol(name="fresh_sym", path=repo, session="sym-sess")
            d_s3_text = "\n".join(c["text"] for c in d_s3["content"])
            assert d_s3["isError"] is False and "changed since it was sent" in d_s3_text, d_s3

            for bad_args in (
                {"path": repo},
                {"name": "pay", "outline": True, "path": shop_py},
                {"outline": True},
                {"outline": True, "path": repo},
            ):
                err = mcp.find_symbol(**bad_args)
                assert err["isError"] is True and err["content"][0]["text"].startswith("graph: "), (bad_args, err)
        finally:
            mcp.close()
        print("ok   MCP find_symbol supports lookup, outline, pagination, mentions, near-miss, session memory, and errors")
        print("ALL SYMBOL TESTS PASSED")
    finally:
        run_cli(["daemon", "stop"], env)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
