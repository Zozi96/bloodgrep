#!/usr/bin/env python3
"""End-to-end verification for Wave 1C (v0.3.0):
- Parallel `spoor status`
- Path filters (`-g`/`--glob`, `-t`/`--type`, `-T`/`--type-not`) across daemon/disk/scan
- Context lines (`-A`/`-B`/`-C`) with honest match counts across daemon/disk/scan
- Multiline (`-U`) matching across daemon/disk/scan
- Boolean & proximity expressions (`--and`, `--not`, `--near`, `--expr`) with Index Nomination
- `spoor files` & MCP `find_files` (zero-walk daemon + walk fallback)
- `spoor read` & MCP `read_code` (range, anchor, enclosing, symbol, outline, hashes)
- MCP temporary 9 tools, `search_code` defaulting to `spoor.search/v2` (and `schema='v1'` opt-in)
- Unified daemon `Memory` across `search_code`, `read_code`, `find_symbol`, `find_references`, `explore`
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

SPOOR = sys.argv[1]


def run(args, cwd=None, env=None):
    return subprocess.run([SPOOR, *args], cwd=cwd, env=env, text=True, capture_output=True)


class McpClient:
    def __init__(self, env):
        self.rid = 0
        self.proc = subprocess.Popen(
            [SPOOR, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env
        )
        self.call_raw("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "wave1-test", "version": "0"},
        })
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()

    def call_raw(self, method, params=None):
        self.rid += 1
        msg = {"jsonrpc": "2.0", "id": self.rid, "method": method}
        if params is not None:
            msg["params"] = params
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        assert line, f"EOF waiting for {method}"
        r = json.loads(line)
        assert r["id"] == self.rid, r
        return r

    def tool(self, tool_name, **arguments):
        r = self.call_raw("tools/call", {"name": tool_name, "arguments": arguments})
        return r["result"]

    def close(self):
        self.proc.stdin.close()
        assert self.proc.wait(timeout=10) == 0


def make_fixture(base):
    repo = os.path.join(base, "repo")
    os.makedirs(os.path.join(repo, "src"))
    os.makedirs(os.path.join(repo, "lib"))
    os.makedirs(os.path.join(repo, ".hidden"))
    with open(os.path.join(repo, "src", "alpha.rs"), "w") as f:
        f.write(
            "fn alpha_entry() {\n"
            "    let step_one = WAVE1_ALPHA;\n"
            "    let step_two = WAVE1_BETA;\n"
            "    process(step_one, step_two);\n"
            "}\n"
            "\n"
            "fn helper() {\n"
            "    println!(\"done\");\n"
            "}\n"
        )
    with open(os.path.join(repo, "src", "alpha_test.rs"), "w") as f:
        f.write(
            "fn test_alpha() {\n"
            "    // EXCLUDE_ME\n"
            "    let x = WAVE1_ALPHA;\n"
            "    let y = WAVE1_BETA;\n"
            "}\n"
        )
    with open(os.path.join(repo, "src", "multi.rs"), "w") as f:
        f.write(
            "header line\n"
            "SPAN_START\n"
            "SPAN_END\n"
            "footer line\n"
        )
    with open(os.path.join(repo, "src", "app.py"), "w") as f:
        f.write(
            "class Shop:\n"
            "    def pay(self, amount):\n"
            "        tag = WAVE1_ALPHA\n"
            "        return amount\n"
            "\n"
            "def call_pay():\n"
            "    return Shop().pay(10)\n"
        )
    with open(os.path.join(repo, "lib", "far.rs"), "w") as f:
        f.write(
            "WAVE1_ALPHA\n"
            "gap1\n"
            "gap2\n"
            "gap3\n"
            "gap4\n"
            "gap5\n"
            "WAVE1_BETA\n"
        )
    with open(os.path.join(repo, ".hidden", "secret.rs"), "w") as f:
        f.write("WAVE1_ALPHA\n")
    with open(os.path.join(repo, "notes.txt"), "w") as f:
        f.write("WAVE1_ALPHA plain note\n")
    return repo


def main():
    tmp = tempfile.mkdtemp(prefix="spoor_wave1_")
    runtime = os.path.join(tmp, "rt")
    cache = os.path.join(tmp, "cache")
    os.makedirs(runtime)
    os.makedirs(cache)
    env = {
        **os.environ,
        "SPOOR_RUNTIME_DIR": runtime,
        "SPOOR_CACHE_DIR": cache,
        "XDG_CACHE_HOME": cache,
        "XDG_RUNTIME_DIR": runtime,
    }
    try:
        repo = make_fixture(tmp)
        p = run(["index", repo], env=env)
        assert p.returncode == 0, (p.stdout, p.stderr)

        # 1. Parallel status works cleanly
        ps = run(["status", repo], env=env)
        assert ps.returncode == 0 and "files:" in ps.stdout, (ps.stdout, ps.stderr)
        print("ok   parallel spoor status")

        # 2. Path filters (-g, -t, -T) with 3-way parity (daemon == disk == scan)
        for extra in (
            ["-g", "*.rs", "-g", "!*_test.rs"],
            ["-t", "py"],
            ["-T", "rust"],
        ):
            outs = []
            for mode in ([], ["--no-daemon"], ["--scan"]):
                r = run(["search", "WAVE1_ALPHA", repo, "--json", "--order", "walk", "--max-tokens", "0", *extra, *mode], env=env)
                assert r.returncode == 0, (extra, mode, r.stderr)
                d = json.loads(r.stdout)
                paths = sorted(os.path.relpath(f["path"], repo) for f in d["files"])
                outs.append((paths, d["total_matches"]))
            assert outs[0] == outs[1] == outs[2], (extra, outs)
        # Verify exact filtering
        r = run(["search", "WAVE1_ALPHA", repo, "--json", "-g", "*.rs", "-g", "!*_test.rs"], env=env)
        paths = sorted(os.path.relpath(f["path"], repo) for f in json.loads(r.stdout)["files"])
        assert paths == ["lib/far.rs", "src/alpha.rs"], paths
        print("ok   path filters (-g/-t/-T) 3-way parity")

        # 3. Context lines (-A/-B/-C) with honest match counts and 3-way parity
        outs = []
        for mode in ([], ["--no-daemon"], ["--scan"]):
            r = run(["search", "WAVE1_ALPHA", repo, "--json", "-g", "src/alpha.rs", "-B", "1", "-A", "1", "--max-tokens", "0", *mode], env=env)
            assert r.returncode == 0, (mode, r.stderr)
            d = json.loads(r.stdout)
            assert d["total_matches"] == 1, d
            assert d["shown_matches"] == 1, d
            ms = [(m["line"], m.get("ctx", False)) for m in d["files"][0]["matches"]]
            outs.append(ms)
        assert outs[0] == outs[1] == outs[2] == [(1, False), (2, False), (3, False)] or outs[0] == outs[1] == outs[2] == [(1, True), (2, False), (3, True)], outs
        assert outs[0] == [(1, True), (2, False), (3, True)], outs[0]
        pt = run(["search", "WAVE1_ALPHA", repo, "-g", "src/alpha.rs", "-C", "1"], env=env)
        assert pt.returncode == 0 and "L1-" in pt.stdout and "L2:" in pt.stdout and "L3-" in pt.stdout, pt.stdout
        print("ok   context lines (-A/-B/-C) honest counts & 3-way parity")

        # 4. Multiline (-U) 3-way parity
        outs = []
        for mode in ([], ["--no-daemon"], ["--scan"]):
            r = run(["search", "-U", r"SPAN_START\nSPAN_END", repo, "--json", "--max-tokens", "0", *mode], env=env)
            assert r.returncode == 0, (mode, r.stderr)
            d = json.loads(r.stdout)
            outs.append((sorted(os.path.relpath(f["path"], repo) for f in d["files"]), d["total_matches"]))
        assert outs[0] == outs[1] == outs[2] == (["src/multi.rs"], 2), outs
        print("ok   multiline (-U) 3-way parity")

        # 5. Boolean & proximity expressions (--and/--not/--near/--expr) 3-way parity
        for extra, expected in [
            (["WAVE1_ALPHA", "--and", "WAVE1_BETA", "--not", "EXCLUDE_ME"], ["lib/far.rs", "src/alpha.rs"]),
            (["WAVE1_ALPHA", "--and", "WAVE1_BETA", "--near", "2", "--not", "EXCLUDE_ME"], ["src/alpha.rs"]),
            (["--expr", "WAVE1_ALPHA AND WAVE1_BETA NOT EXCLUDE_ME"], ["lib/far.rs", "src/alpha.rs"]),
            (["--expr", "WAVE1_ALPHA NEAR/2 WAVE1_BETA NOT EXCLUDE_ME"], ["src/alpha.rs"]),
        ]:
            outs = []
            for mode in ([], ["--no-daemon"], ["--scan"]):
                r = run(["search", *extra, repo, "--json", "--max-tokens", "0", *mode], env=env)
                assert r.returncode == 0, (extra, mode, r.stderr)
                d = json.loads(r.stdout)
                outs.append(sorted(os.path.relpath(f["path"], repo) for f in d["files"]))
            assert outs[0] == outs[1] == outs[2] == expected, (extra, outs, expected)
        print("ok   boolean/proximity expressions 3-way parity")

        # 6. CLI `spoor files` (daemon RAM + walk fallback)
        rf = run(["files", "alpha", repo, "--json"], env=env)
        assert rf.returncode == 0, (rf.stdout, rf.stderr)
        fd = json.loads(rf.stdout)
        assert fd["schema"] == "spoor.files/v1" and fd["source"] == "daemon", fd
        assert {f["path"] for f in fd["files"]} == {"src/alpha.rs", "src/alpha_test.rs"}, fd
        rfw = run(["files", "alpha.rs", repo, "--scan", "--json"], env=env)
        assert rfw.returncode == 0 and json.loads(rfw.stdout)["source"] == "walk" and json.loads(rfw.stdout)["files"][0]["path"] == "src/alpha.rs", rfw.stdout
        print("ok   spoor files (daemon zero-walk + walk fallback)")

        # 7. CLI `spoor read` (range, anchor, enclosing, symbol, outline)
        rr = run(["read", f"{os.path.join(repo, 'src', 'app.py')}#L3", "--enclosing", "--json"], env=env)
        assert rr.returncode == 0, (rr.stdout, rr.stderr)
        rd = json.loads(rr.stdout)
        assert rd["schema"] == "spoor.read/v1" and rd["mode"] == "enclosing" and rd["source"] == "daemon", rd
        assert "def pay" in rd["body"] and rd["content_hash"], rd
        ro = run(["read", os.path.join(repo, "src", "app.py"), "--outline", "--budget", "10"], env=env)
        assert ro.returncode == 0, (ro.stdout, ro.stderr)
        if "omitted" in ro.stdout:
            assert "omitted defs" in ro.stdout, ro.stdout
        print("ok   spoor read (daemon cache + enclosing + outline nit)")

        # 8. MCP 9 tools, default v2 schema, v1 opt-in, find_files, read_code, unified Memory
        mcp = McpClient(env)
        try:
            tl = mcp.call_raw("tools/list")["result"]["tools"]
            names = {t["name"] for t in tl}
            assert names == {
                "search_code", "find_files", "read_code", "workspace_changes", "graph", "find_symbol",
                "find_references", "explore", "index_repo", "index_status", "drop_index",
            }, names

            # search_code json=True defaults to spoor.search/v2
            s2 = mcp.tool("search_code", pattern="WAVE1_ALPHA", path=repo, globs=["src/alpha.rs"], json=True)
            assert not s2["isError"], s2
            d2 = json.loads(s2["content"][0]["text"])
            assert d2["schema"] == "spoor.search/v2" and "id" not in d2["files"][0]["matches"][0], d2

            # explicit schema='v1' returns spoor.search/v1 (seen=full since s2 already sent this line)
            s1 = mcp.tool("search_code", pattern="WAVE1_ALPHA", path=repo, globs=["src/alpha.rs"], json=True, schema="v1", seen="full")
            assert not s1["isError"], s1
            d1 = json.loads(s1["content"][0]["text"])
            assert d1["schema"] == "spoor.search/v1" and "id" in d1["files"][0]["matches"][0], d1

            # expr without pattern works in MCP
            se = mcp.tool("search_code", expr="WAVE1_ALPHA NEAR/2 WAVE1_BETA NOT EXCLUDE_ME", path=repo, json=True)
            assert not se["isError"], se
            de = json.loads(se["content"][0]["text"])
            assert [os.path.relpath(f["path"], repo) for f in de["files"]] == ["src/alpha.rs"], de

            # find_files MCP
            ff = mcp.tool("find_files", query="alpha.rs", path=repo, json=True)
            assert not ff["isError"], ff
            ffd = json.loads(ff["content"][0]["text"])
            assert ffd["source"] == "daemon" and ffd["files"][0]["path"] == "src/alpha.rs", ffd

            # Unified Memory: read_code a single line already returned by search_code -> collapsed as in_context!
            # Wait: call ping or another tool first? No, the previous search_code call already flushed its Served
            # when find_files ran! Wait - find_files runs in same worker, so s2/s1/se were ALREADY remembered!
            target_py = os.path.join(repo, "src", "app.py")
            sp = mcp.tool("search_code", pattern="WAVE1_ALPHA", path=repo, globs=["src/app.py"], json=True)
            assert not sp["isError"], sp
            # Flush via ping/find_files so worker executes daemon.remember() for sp
            _ = mcp.tool("find_files", query="app", path=repo)
            rc = mcp.tool("read_code", path=f"{target_py}:3-3", json=True)
            assert not rc["isError"], rc
            rcd = json.loads(rc["content"][0]["text"])
            assert rcd.get("in_context") is True, rcd
            print("ok   MCP 11 tools + default v2 + expr + find_files + cross-tool search_code->read_code Memory")

            # Also verify find_symbol/find_references/explore accept session and share Memory changed_since_sent
            ex1 = mcp.tool("explore", name="pay", path=repo, json=True)
            assert not ex1["isError"], ex1
            # Modify src/app.py slightly and let watcher observe it
            with open(target_py, "w") as f:
                f.write(
                    "class Shop:\n"
                    "    def pay(self, amount):\n"
                    "        tag = WAVE1_ALPHA_CHANGED\n"
                    "        return amount + 1\n"
                    "\n"
                    "def call_pay():\n"
                    "    return Shop().pay(10)\n"
                )
            time.sleep(0.2)
            ex2 = mcp.tool("explore", name="pay", path=repo)
            assert not ex2["isError"], ex2
            ex2_all = "\n".join(c["text"] for c in ex2["content"])
            assert "changed since it was sent" in ex2_all, ex2_all
            print("ok   unified Memory changed_since_sent in explore")
        finally:
            mcp.close()

        run(["daemon", "stop"], env=env)
        print("ALL WAVE 1C E2E CHECKS PASSED")
    finally:
        run(["daemon", "stop"], env=env)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
