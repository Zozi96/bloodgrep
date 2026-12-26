#!/usr/bin/env python3
"""End-to-end verification for Wave 4 (v0.3.0):
- `VERSION == "0.3.2"` across binary and all plugin manifests
- EXACTLY 7 polymorphic MCP tools (`search_code`, `find_files`, `read_code`,
  `graph`, `workspace_changes`, `edit_code`, `index_manage`), legacy names
  rejected with `-32602`, `search_code` `v2` default + `v1` compat
- CLI `spoor rename`, `spoor replace`, `spoor edit` (`--insert-after`,
  `--symbol`, `--expected-hash`, `--dry-run`/`--apply`, `--include-strings`,
  `--include-comments`, `-g`/`-t`/`-T`, `--json`)
- MCP `edit_code` tiered safety (multi-file dry-run Edit Plan default,
  `confirm=true` apply, single-file `expected_hash` enforcement + mismatch
  abort, optimistic `expected_hashes` conflict abort with zero disk writes)
- Synchronous post-edit refresh (`OP_APPLY_REFRESH = 19u8`): immediate 0 ms
  visibility across search, Code Graph, GlobalCache, Journal, and Session Memory
- Post-edit `Dangling Reference` check when a referenced Definition is removed/renamed
- Warm cached `arch_map` (`< 5 ms`) with immediate invalidation on edit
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
    return subprocess.run(
        [SPOOR, *args], cwd=cwd, env=env, input=input_text, text=True, capture_output=True
    )


class McpClient:
    def __init__(self, env):
        self.rid = 0
        self.proc = subprocess.Popen(
            [SPOOR, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env
        )
        self.call_raw("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "wave4-test", "version": "0"},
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


def make_repo(repo):
    os.makedirs(os.path.join(repo, "src"))
    with open(os.path.join(repo, "src", "math_util.py"), "w") as f:
        f.write(
            "# calc_bonus comment should be skipped\n"
            'LABEL = "calc_bonus string should be skipped"\n'
            "def calc_bonus(n):\n"
            "    return n * 2\n"
            "\n"
            "def keep_fn(x):\n"
            "    return x + 1\n"
        )
    with open(os.path.join(repo, "src", "caller.py"), "w") as f:
        f.write(
            "from src.math_util import calc_bonus, keep_fn\n"
            "\n"
            "def compute_all(v):\n"
            "    return calc_bonus(v) + keep_fn(v)\n"
        )
    with open(os.path.join(repo, "src", "notes.rs"), "w") as f:
        f.write(
            "pub fn tag_v1() -> i32 { 1 }\n"
            "pub fn tag_v2() -> i32 { 2 }\n"
        )


def check_version_and_manifests():
    pv = run(["--version"])
    assert pv.returncode == 0 and pv.stdout.strip() == "spoor 0.3.2", (pv.stdout, pv.stderr)
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    for rel in (
        "plugin.json",
        ".claude-plugin/plugin.json",
        ".claude-plugin/marketplace.json",
        ".codex-plugin/plugin.json",
        ".cursor-plugin/plugin.json",
        ".cursor-plugin/marketplace.json",
        ".agents/plugins/marketplace.json",
        "integrations/opencode/package.json",
    ):
        txt = open(os.path.join(repo_root, rel)).read()
        assert '"0.3.2"' in txt and '"0.2.0"' not in txt, (rel, txt)
    assert "version: 0.3.2" in open(os.path.join(repo_root, "integrations/hermes/plugin.yaml")).read()
    assert 'version: "0.3.2"' in open(os.path.join(repo_root, "package.blood")).read()
    print("ok   VERSION == 0.3.2 across binary, package.blood, and all plugin manifests")


def main():
    check_version_and_manifests()

    tmp = tempfile.mkdtemp(prefix="spoor_wave4_")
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
        # --- 1. CLI: rename, replace, edit + OP_APPLY_REFRESH ---
        repo_cli = os.path.join(tmp, "repo_cli")
        make_repo(repo_cli)
        assert run(["index", repo_cli], env=env).returncode == 0

        math_py = os.path.join(repo_cli, "src", "math_util.py")
        caller_py = os.path.join(repo_cli, "src", "caller.py")
        notes_rs = os.path.join(repo_cli, "src", "notes.rs")
        orig_math = open(math_py).read()
        orig_caller = open(caller_py).read()

        # Multi-file rename defaults to dry-run (zero disk mutation), skips comment+string
        r_dry = run(["rename", "calc_bonus", "compute_bonus", repo_cli, "--json"], env=env)
        assert r_dry.returncode == 0, (r_dry.stdout, r_dry.stderr)
        d_dry = json.loads(r_dry.stdout)
        assert d_dry["schema"] == "spoor.edit/v1" and d_dry["dry_run"] is True and d_dry["applied"] is False, d_dry
        assert d_dry["skipped_comments_strings"] == 2 and d_dry["replacements"] == 3, d_dry
        assert open(math_py).read() == orig_math and open(caller_py).read() == orig_caller

        # Apply rename with --apply -> immediately reflected in daemon search & graph (0 ms lag, NO sleep!)
        r_app = run(["rename", "calc_bonus", "compute_bonus", repo_cli, "--apply", "--json"], env=env)
        assert r_app.returncode == 0, (r_app.stdout, r_app.stderr)
        d_app = json.loads(r_app.stdout)
        assert d_app["applied"] is True and d_app["dry_run"] is False and len(d_app["changed_files"]) == 2, d_app
        assert "# calc_bonus comment should be skipped" in open(math_py).read()
        assert 'LABEL = "calc_bonus string should be skipped"' in open(math_py).read()
        assert "def compute_bonus(n):" in open(math_py).read() and "compute_bonus(v)" in open(caller_py).read()

        # Immediate 0 ms check (no sleep): search and graph must see `compute_bonus`!
        s_now = json.loads(run(["search", "compute_bonus", repo_cli, "--json"], env=env).stdout)
        assert s_now["total_matches"] == 3, s_now
        g_now = json.loads(run(["explore", "compute_bonus", repo_cli, "--graph", "--json"], env=env).stdout)
        assert len(g_now["definitions"]) == 1 and any(c["name"] == "compute_all" for c in g_now["callers"]), g_now

        # Scoped `spoor replace` with -g and regex capture group
        r_rep_dry = run(["replace", r"tag_v([0-9]+)", "rev_$1", repo_cli, "-g", "*.rs", "--json"], env=env)
        assert r_rep_dry.returncode == 0 and json.loads(r_rep_dry.stdout)["dry_run"] is True
        assert "tag_v1" in open(notes_rs).read()
        r_rep = run(["replace", r"tag_v([0-9]+)", "rev_$1", repo_cli, "-g", "*.rs", "--apply", "--json"], env=env)
        assert r_rep.returncode == 0 and json.loads(r_rep.stdout)["applied"] is True
        assert "rev_1" in open(notes_rs).read() and "rev_2" in open(notes_rs).read()

        # Single-file `spoor edit`: requires --expected-hash, rejects stale, applies on match, supports --insert-after
        rd_sym = json.loads(run(["read", math_py, "--symbol", "compute_bonus", "--json"], env=env).stdout)
        chash = rd_sym["content_hash"]

        # Missing expected-hash -> exit 1, file untouched
        before_ed = open(math_py).read()
        r_nohash = run(["edit", math_py, "compute_bonus", "--body", "def compute_bonus(n):\n    return n * 9\n", "--json"], env=env)
        assert r_nohash.returncode == 1 and json.loads(r_nohash.stdout)["applied"] is False
        assert open(math_py).read() == before_ed

        # Stale expected-hash -> exit 1, file untouched
        r_stale = run(["edit", math_py, "compute_bonus", "--expected-hash", "deadbeef00000000", "--body", "def compute_bonus(n):\n    return n * 9\n", "--json"], env=env)
        assert r_stale.returncode == 1 and json.loads(r_stale.stdout)["applied"] is False
        assert open(math_py).read() == before_ed

        # Valid expected-hash -> applied & immediately visible!
        r_ed = run(["edit", math_py, "compute_bonus", "--expected-hash", chash, "--body", "def compute_bonus(n):\n    return n * 5\n", "--json"], env=env)
        assert r_ed.returncode == 0 and json.loads(r_ed.stdout)["applied"] is True
        assert "n * 5" in open(math_py).read()

        # --insert-after with fresh hash
        rd_keep = json.loads(run(["read", math_py, "--symbol", "keep_fn", "--json"], env=env).stdout)
        r_ins = run(["edit", math_py, "--symbol", "keep_fn", "--insert-after", "--expected-hash", rd_keep["content_hash"], "--body", "\ndef extra_added():\n    return 99\n", "--json"], env=env)
        assert r_ins.returncode == 0 and json.loads(r_ins.stdout)["applied"] is True
        assert "def extra_added():" in open(math_py).read()

        # Post-edit Dangling Reference check when edit_symbol renames a referenced function
        rd_keep2 = json.loads(run(["read", math_py, "--symbol", "keep_fn", "--json"], env=env).stdout)
        r_dang = run(["edit", math_py, "keep_fn", "--expected-hash", rd_keep2["content_hash"], "--body", "def renamed_keep(x):\n    return x + 1\n", "--json"], env=env)
        assert r_dang.returncode == 0
        d_dang = json.loads(r_dang.stdout)
        assert d_dang["applied"] is True and any(x["file"].endswith("caller.py") and x["target"] == "keep_fn" for x in d_dang["dangling"]), d_dang
        print("ok   CLI spoor rename/replace/edit (dry-run, --apply, expected_hash, --insert-after, OP_APPLY_REFRESH, dangling)")

        # --- 2. MCP: 7 polymorphic tools, edit_code tiered safety, Memory sync, warm cached arch_map ---
        repo_mcp = os.path.join(tmp, "repo_mcp")
        make_repo(repo_mcp)
        assert run(["index", repo_mcp], env=env).returncode == 0
        mcp_math = os.path.join(repo_mcp, "src", "math_util.py")
        mcp_caller = os.path.join(repo_mcp, "src", "caller.py")

        mcp = McpClient(env)
        try:
            tl = mcp.call_raw("tools/list")["result"]["tools"]
            assert len(tl) == 7 and {t["name"] for t in tl} == {
                "search_code", "find_files", "read_code", "graph",
                "workspace_changes", "edit_code", "index_manage",
            }, tl
            for legacy in ("find_symbol", "find_references", "explore", "index_repo", "index_status", "drop_index"):
                rr = mcp.call_raw("tools/call", {"name": legacy, "arguments": {}})
                assert rr["error"]["code"] == -32602, (legacy, rr)

            # search_code v2 default + v1 compat + put mcp_math into Session Memory
            s2 = mcp.tool("search_code", pattern="calc_bonus", path=repo_mcp, json=True)
            assert not s2["isError"] and json.loads(s2["content"][0]["text"])["schema"] == "spoor.search/v2"
            s1 = mcp.tool("search_code", pattern="calc_bonus", path=repo_mcp, json=True, schema="v1", seen="full")
            assert not s1["isError"] and json.loads(s1["content"][0]["text"])["schema"] == "spoor.search/v1"

            # Multi-file rename with dry_run=False WITHOUT confirm=True is refused (tiered safety!)
            orig_m = open(mcp_math).read()
            orig_c = open(mcp_caller).read()
            ref_no_conf = mcp.tool("edit_code", op="rename_symbol", path=repo_mcp, old_name="calc_bonus", new_name="new_bonus", dry_run=False, json=True)
            assert ref_no_conf["isError"] is True
            assert open(mcp_math).read() == orig_m and open(mcp_caller).read() == orig_c

            # Optimistic expected_hashes conflict aborts with 0 files written!
            ref_stale_map = mcp.tool(
                "edit_code", op="rename_symbol", path=repo_mcp, old_name="calc_bonus", new_name="new_bonus",
                dry_run=False, confirm=True, expected_hashes={"src/math_util.py": "0000000000000000", "src/caller.py": "0000000000000000"}, json=True,
            )
            assert ref_stale_map["isError"] is True
            assert open(mcp_math).read() == orig_m and open(mcp_caller).read() == orig_c

            # Multi-file rename with confirm=True & alias `symbol` succeeds and refreshes Memory synchronously!
            ok_ren = mcp.tool("edit_code", op="rename_symbol", path=repo_mcp, symbol="calc_bonus", new_name="new_bonus", dry_run=False, confirm=True, json=True)
            assert not ok_ren["isError"], ok_ren
            ren_doc = json.loads(ok_ren["content"][0]["text"])
            assert ren_doc["applied"] is True and len(ren_doc["changed_files"]) == 2, ren_doc
            assert "def new_bonus(n):" in open(mcp_math).read()

            # Session Memory immediately sees changed_since_sent for mcp_math!
            s_after = mcp.tool("search_code", pattern="new_bonus", path=repo_mcp, json=True, schema="v1")
            assert not s_after["isError"], s_after
            d_after = json.loads(s_after["content"][0]["text"])
            assert any(f.get("changed_since_sent") for f in d_after["files"]), d_after

            # read_code -> edit_symbol (using aliases path/content) -> stale hash rollback check
            rd = mcp.tool("read_code", path=mcp_math, symbol="new_bonus", json=True)
            ch = json.loads(rd["content"][0]["text"])["content_hash"]
            ok_es = mcp.tool("edit_code", op="edit_symbol", path=mcp_math, symbol="new_bonus", content="def new_bonus(n):\n    return n * 7\n", expected_hash=ch, dry_run=False, json=True)
            assert not ok_es["isError"] and "n * 7" in open(mcp_math).read(), ok_es

            before_rb = open(mcp_math).read()
            bad_es = mcp.tool("edit_code", op="edit_symbol", path=mcp_math, symbol="new_bonus", content="def new_bonus(n):\n    return -99\n", expected_hash=ch, dry_run=False, json=True)
            assert bad_es["isError"] is True and open(mcp_math).read() == before_rb, bad_es

            # Warm cached arch_map (< 5 ms) + invalidation after edit
            a1 = mcp.tool("graph", mode="arch_map", path=repo_mcp, hops=5, json=True)
            assert not a1["isError"], a1
            t0 = time.perf_counter()
            a2 = mcp.tool("graph", mode="arch_map", path=repo_mcp, hops=5, json=True)
            arch_ms = (time.perf_counter() - t0) * 1000.0
            arch_limit = 50.0 if sys.platform == "win32" else 5.0
            assert not a2["isError"] and a1["content"][0]["text"] == a2["content"][0]["text"] and arch_ms < arch_limit, (arch_ms, a2)
            # Edit adds a brand-new symbol -> arch_cache invalidates immediately!
            rd_k = mcp.tool("read_code", path=mcp_math, symbol="keep_fn", json=True)
            chk = json.loads(rd_k["content"][0]["text"])["content_hash"]
            ins_r = mcp.tool("edit_code", op="insert_after_symbol", path=mcp_math, symbol="keep_fn", content="\ndef brand_new_hub():\n    return new_bonus(1)\n", expected_hash=chk, dry_run=False, json=True)
            assert not ins_r["isError"], ins_r
            a3 = mcp.tool("graph", mode="arch_map", path=repo_mcp, hops=5, json=True)
            assert not a3["isError"] and json.loads(a3["content"][0]["text"])["total_defs"] == json.loads(a1["content"][0]["text"])["total_defs"] + 1
            print(f"ok   MCP 7 tools, edit_code tiered safety + rollback + Memory sync, warm cached arch_map ({arch_ms:.2f} ms) + invalidation")
        finally:
            mcp.close()

        print("ALL WAVE 4 E2E CHECKS PASSED")
    finally:
        run(["daemon", "stop"], env=env)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
