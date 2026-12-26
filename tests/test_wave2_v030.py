#!/usr/bin/env python3
"""End-to-end verification for Wave 2 (v0.3.0):
- `spoor changes --mode files` & MCP `workspace_changes` (live Added/Modified/Deleted via OP_CHANGES)
- `deleted_since_sent` in Session memory across `search_code` and `read_code`
- `spoor changes --mode dangling` & MCP `workspace_changes(mode='dangling')` detecting references to
  deleted files and removed definitions while skipping comments/strings
- Hooks v0.3: 499 vs 500 unindexed threshold, indexed <500 active, Glob/find/fd redirect,
  Grep/rg -g/-t/-A/-B/-C/-U capture, advisory non-blocking Dangling Reference warnings on rm &
  removed definition, non-mutating SessionStart.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

SPOOR = sys.argv[1]


def run(args, cwd=None, env=None, input_text=None):
    return subprocess.run([SPOOR, *args], cwd=cwd, env=env, input=input_text, text=True, capture_output=True)


class McpClient:
    def __init__(self, env):
        self.rid = 0
        self.proc = subprocess.Popen(
            [SPOOR, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env
        )
        self.call_raw("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "wave2-test", "version": "0"},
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


def hook_call(payload, env, event="pre-tool", agent="claude"):
    p = run(["hook", event, "--agent", agent], env=env, input_text=json.dumps(payload))
    assert p.returncode == 0, (p.stdout, p.stderr)
    return json.loads(p.stdout) if p.stdout.strip() else None


def main():
    tmp = tempfile.mkdtemp(prefix="spoor_wave2_")
    rt = os.path.join(tmp, "rt")
    ca = os.path.join(tmp, "ca")
    os.makedirs(rt)
    os.makedirs(ca)
    env = {
        **os.environ,
        "SPOOR_RUNTIME_DIR": rt,
        "SPOOR_CACHE_DIR": ca,
        "XDG_RUNTIME_DIR": rt,
        "XDG_CACHE_HOME": ca,
    }
    try:
        # --- Part A: Live Journal Added/Modified/Deleted + OP_CHANGES + deleted_since_sent + dangling ---
        repo = os.path.join(tmp, "repo")
        os.makedirs(os.path.join(repo, "src"))
        victim_py = os.path.join(repo, "src", "legacy_util.py")
        keep_py = os.path.join(repo, "src", "keep.py")
        mod_py = os.path.join(repo, "src", "mod.py")
        with open(victim_py, "w") as f:
            f.write("def old_helper():\n    return 42\n")
        with open(keep_py, "w") as f:
            f.write(
                "from src.legacy_util import old_helper\n"
                "# legacy_util old_helper comment only\n"
                "MSG = \"old_helper legacy_util string only\"\n"
                "def run_keep():\n"
                "    return old_helper()\n"
            )
        with open(mod_py, "w") as f:
            f.write("VALUE = 1\n")

        p = run(["index", repo], env=env)
        assert p.returncode == 0, (p.stdout, p.stderr)

        mcp = McpClient(env)
        try:
            # Verify 7 consolidated polymorphic MCP tools exposed
            tl = mcp.call_raw("tools/list")["result"]["tools"]
            names = {t["name"] for t in tl}
            assert len(tl) == 7 and names == {
                "search_code", "find_files", "read_code", "graph",
                "workspace_changes", "edit_code", "index_manage",
            }, names

            # Put victim_py and keep_py into session Memory via search_code
            r1 = mcp.tool("search_code", pattern="old_helper", path=repo, json=True)
            assert not r1["isError"], r1
            # Flush Served via a second call
            _ = mcp.tool("find_files", query="keep", path=repo)

            # Mutate workspace: add, modify, delete
            added_py = os.path.join(repo, "src", "brand_new.py")
            with open(added_py, "w") as f:
                f.write("def fresh():\n    return 1\n")
            with open(mod_py, "w") as f:
                f.write("VALUE = 2\n")
            os.remove(victim_py)
            time.sleep(0.15)

            # 1. spoor changes --mode files detects added, modified, deleted
            rc = run(["changes", "--mode", "files", repo, "--json"], env=env)
            assert rc.returncode == 0, (rc.stdout, rc.stderr)
            cd = json.loads(rc.stdout)
            assert cd["schema"] == "spoor.changes/v1" and cd["source"] == "daemon", cd
            by_rel = {e["rel"]: e["kind"] for e in cd["files"]}
            assert by_rel.get("src/brand_new.py") == "added", by_rel
            assert by_rel.get("src/mod.py") == "modified", by_rel
            assert by_rel.get("src/legacy_util.py") == "deleted", by_rel
            print("ok   spoor changes --mode files tracks added/modified/deleted live")

            # 2. MCP workspace_changes(mode='files') matches
            mc = mcp.tool("workspace_changes", mode="files", path=repo, json=True)
            assert not mc["isError"], mc
            mcd = json.loads(mc["content"][0]["text"])
            assert {e["rel"]: e["kind"] for e in mcd["files"]}.get("src/legacy_util.py") == "deleted", mcd

            # 3. deleted_since_sent surfaces in search_code (v2 + v1) and read_code!
            r2 = mcp.tool("search_code", pattern="old_helper", path=repo, json=True)
            assert not r2["isError"], r2
            d2 = json.loads(r2["content"][0]["text"])
            assert "src/legacy_util.py" in d2.get("deleted_since_sent", []), d2

            rr = mcp.tool("read_code", path=f"{keep_py}:1-5", json=True)
            assert not rr["isError"], rr
            rrd = json.loads(rr["content"][0]["text"])
            assert "src/legacy_util.py" in rrd.get("deleted_since_sent", []), rrd
            print("ok   deleted_since_sent surfaces in search_code and read_code")

            # 4. spoor changes --mode dangling & MCP workspace_changes(mode='dangling')
            rd = run(["changes", "--mode", "dangling", repo, "--removed-def", "old_helper", "--json"], env=env)
            assert rd.returncode == 0, (rd.stdout, rd.stderr)
            dd = json.loads(rd.stdout)
            assert dd["schema"] == "spoor.changes/v1" and dd["mode"] == "dangling", dd
            hits = [(x["file"], x["line"], x["target"], x["target_kind"]) for x in dd["dangling"]]
            assert any(h[0] == "src/keep.py" and h[1] == 1 and h[3] == "deleted_file" for h in hits), hits
            assert any(h[0] == "src/keep.py" and h[1] == 5 and h[2] == "old_helper" and h[3] == "removed_definition" for h in hits), hits
            assert not any(h[1] in (2, 3) for h in hits), f"comment/string leaked into dangling refs: {hits}"

            md = mcp.tool("workspace_changes", mode="dangling", path=repo, removed_defs=["old_helper"], json=True)
            assert not md["isError"], md
            mdd = json.loads(md["content"][0]["text"])
            assert len(mdd["dangling"]) == len(dd["dangling"]), (mdd, dd)
            print("ok   spoor changes & workspace_changes dangling mode (skips comments/strings)")
        finally:
            mcp.close()

        # --- Part B: Hooks v0.3 ---
        small499 = os.path.join(tmp, "small499")
        big500 = os.path.join(tmp, "big500")
        os.makedirs(small499)
        os.makedirs(big500)
        for i in range(499):
            with open(os.path.join(small499, f"f{i}.py"), "w") as f:
                f.write("x = 1\n")
        for i in range(500):
            with open(os.path.join(big500, f"f{i}.py"), "w") as f:
                f.write("x = 1\n")

        # 499 unindexed -> pass through; 500 unindexed -> redirect
        out499 = hook_call({"tool_name": "Glob", "tool_input": {"pattern": "*.py", "path": small499}}, env)
        assert out499 is None or out499.get("hookSpecificOutput", {}).get("permissionDecision") != "deny", out499
        out500 = hook_call({"tool_name": "Glob", "tool_input": {"pattern": "*.py", "path": big500}}, env)
        assert out500 and out500["hookSpecificOutput"]["permissionDecision"] == "deny", out500
        assert "find_files" in out500["hookSpecificOutput"]["permissionDecisionReason"] or "spoor files" in out500["hookSpecificOutput"]["permissionDecisionReason"], out500

        # Indexed < 500 files -> active!
        out_idx = hook_call({"tool_name": "Glob", "tool_input": {"pattern": "*.py", "path": repo}}, env)
        assert out_idx and out_idx["hookSpecificOutput"]["permissionDecision"] == "deny", out_idx

        # Shell find & fd redirect
        repo_sh = repo.replace("\\", "/")
        out_find = hook_call({"tool_name": "Bash", "tool_input": {"command": f"find {repo_sh} -name '*.py'"}, "cwd": repo}, env)
        assert out_find and out_find["hookSpecificOutput"]["permissionDecision"] == "deny", out_find
        out_fd = hook_call({"tool_name": "Bash", "tool_input": {"command": "fd -t f keep", "cwd": repo}, "cwd": repo}, env)
        assert out_fd and out_fd["hookSpecificOutput"]["permissionDecision"] == "deny", out_fd
        # Without -t f, fd also lists folders, which spoor does not: it runs as it is
        out_dirs = hook_call({"tool_name": "Bash", "tool_input": {"command": "fd keep", "cwd": repo}, "cwd": repo}, env)
        assert out_dirs is None, out_dirs
        # Side-effectful find -delete passes through
        out_del = hook_call({"tool_name": "Bash", "tool_input": {"command": f"find {repo_sh} -name '*.tmp' -delete"}, "cwd": repo}, env)
        assert out_del is None or out_del.get("hookSpecificOutput", {}).get("permissionDecision") != "deny", out_del

        # Grep / rg with -g, -t, -A/-B/-C, -U intercepted
        for cmd in (
            f"rg -g '*.py' -t py -C 2 -U 'foo' {repo_sh}",
            f"rg -A 1 -B 1 --hidden 'foo' {repo_sh}",
        ):
            og = hook_call({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": repo}, env)
            assert og and og["hookSpecificOutput"]["permissionDecision"] == "deny", (cmd, og)

        # Dangling Reference note on rm and removed definition: advice, never a decision (ADR-0007)
        target_del = os.path.join(repo, "src", "mod_ref.py")
        consumer = os.path.join(repo, "src", "consumer.py")
        with open(target_del, "w") as f:
            f.write("def drop_me():\n    return 9\n")
        with open(consumer, "w") as f:
            f.write("from src.mod_ref import drop_me\nres = drop_me()\n")
        assert run(["index", repo], env=env).returncode == 0
        warn_rm = hook_call({"tool_name": "Bash", "tool_input": {"command": "rm src/mod_ref.py"}, "cwd": repo}, env)
        assert warn_rm and "permissionDecision" not in warn_rm["hookSpecificOutput"], warn_rm
        assert "consumer.py" in warn_rm["hookSpecificOutput"].get("additionalContext", ""), warn_rm
        warn_edit = hook_call({
            "tool_name": "Edit",
            "tool_input": {"file_path": target_del, "old_string": "def drop_me():\n    return 9\n", "new_string": "def renamed_fn():\n    return 9\n"},
            "cwd": repo,
        }, env)
        assert warn_edit and "permissionDecision" not in warn_edit["hookSpecificOutput"], warn_edit
        assert "drop_me" in warn_edit["hookSpecificOutput"].get("additionalContext", ""), warn_edit

        # SessionStart NEVER silently auto-indexes small499
        _ = hook_call({"cwd": small499, "source": "startup"}, env, event="session-start")
        assert not os.path.exists(os.path.join(small499, ".spoor")), "SessionStart must not create .spoor"
        assert os.listdir(os.path.join(ca, "spoor", "indexes")) if os.path.exists(os.path.join(ca, "spoor", "indexes")) else True
        # Ensure small499 is still unindexed
        st_small = run(["status", small499], env=env)
        assert st_small.returncode != 0, st_small.stdout
        print("ok   hooks v0.3 (499/500 threshold, Glob/find/fd, grep flags, dangling notes without a decision, non-mutating SessionStart)")

        print("ALL WAVE 2 E2E CHECKS PASSED")
    finally:
        run(["daemon", "stop"], env=env)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
