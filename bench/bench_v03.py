#!/usr/bin/env python3
"""Deterministic 4-axis benchmark suite for spoor v0.3.0 (0 LLM tokens).

Measures spoor on isolated temporary polyglot corpora with isolated
SPOOR_CACHE_DIR and SPOOR_RUNTIME_DIR (stops daemons and removes temp dirs on
exit, including SIGINT/SIGTERM):

  Axis 1 — Search, Scan & find_files:
    spoor (daemon, disk/--no-daemon, --scan) vs rg (and bgrep/tgrep/fd/bfd if
    installed on PATH; absent tools are reported honestly as not installed) on
    small (500 files) and large (7,000 files) generated polyglot corpora in -l
    and full output, spoor files (zero-walk RAM) vs fd/find, plus JSON v2 vs
    JSON v1 vs rg -n bytes/tokens.

  Axis 2 — Code Graph, Indexing & Live Consistency (0 LLM tokens):
    Single-pass cold build time, base.bgi + graph.bgi disk footprint, user-cache
    (zero-repo-pollution) verification, idle daemon RSS, warm persistent MCP
    query latencies (explore, impact, call_path, file_deps/cycles, dead_code,
    arch_map), and PipesHub-style 7-mutation incremental consistency score
    (live GraphOverlay vs clean --rebuild).

  Axis 3 — Structured Edits & Deletion Safety:
    Runs when edit_code is available (skipped cleanly with --skip-edits).
    Measures edit_code dry-run/apply latency, token footprint vs whole-file
    rewrite, atomic rollback on stale precondition, and Dangling Reference
    detection on deletion.

  Axis 4 — 15-task MCP-vs-MCP deterministic eval:
    15 deterministic tasks across search_code, find_files, read_code, graph,
    workspace_changes, and edit_code. Skips the 2 edit tasks gracefully under
    --skip-edits, enforces exactly 7 MCP tools under --post-consolidate, and
    reports pass rate, call count, latency, and total tokens including full
    tools/list schema overhead.

Usage:
  python3 bench/bench_v03.py ./spoor [--skip-edits] [--post-consolidate]
      [--json OUT] [--markdown OUT] [--runs 7] [--small-n 500] [--large-n 7000]
"""

import argparse
import atexit
import json
import os
import platform
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time


def toks(nbytes):
    return (nbytes + 3) // 4


def timed(argv, env=None, cwd=None, stdin_text=None):
    t0 = time.perf_counter()
    p = subprocess.run(argv, env=env, cwd=cwd, input=stdin_text, capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr, (time.perf_counter() - t0) * 1000.0


def median_cli(argv, env=None, runs=7, accept_rc=(0, 1)):
    timed(argv, env=env)  # warmup
    times, rc, out, err = [], 0, "", ""
    for _ in range(runs):
        rc, out, err, ms = timed(argv, env=env)
        if rc not in accept_rc:
            return {"ok": False, "rc": rc, "stderr": err.strip(), "median_ms": None, "min_ms": None, "max_ms": None, "bytes": 0, "tokens": 0, "out": out}
        times.append(ms)
    nb = len(out.encode("utf-8"))
    return {
        "ok": True,
        "rc": rc,
        "bytes": nb,
        "tokens": toks(nb),
        "median_ms": round(statistics.median(times), 2),
        "min_ms": round(min(times), 2),
        "max_ms": round(max(times), 2),
        "lines": len([ln for ln in out.splitlines() if ln.strip()]),
        "out": out,
    }


def probe_tool(name, version_flag="--version"):
    path = shutil.which(name)
    if not path:
        return {"installed": False, "path": None, "version": "not installed"}
    rc, out, err, _ = timed([path, version_flag])
    first = ((out or err).strip().splitlines() or ["unknown"])[0]
    return {"installed": True, "path": path, "version": first}


def detect_environment(spoor):
    cpu_model = platform.processor() or "unknown"
    try:
        with open("/proc/cpuinfo") as fh:
            for line in fh:
                if line.startswith("model name"):
                    cpu_model = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    mem_gb = None
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    mem_gb = round(kb / (1024 * 1024), 1)
                    break
    except OSError:
        pass
    rc, out, _, _ = timed([spoor, "--version"])
    spoor_ver = out.strip() if rc == 0 else "unknown"
    rivals = {
        "rg": probe_tool("rg"),
        "bgrep": probe_tool("bgrep"),
        "tgrep": probe_tool("tgrep"),
        "fd": probe_tool("fd"),
        "bfd": probe_tool("bfd"),
        "find": probe_tool("find"),
        "codegraph": probe_tool("codegraph"),
        "graphify": probe_tool("graphify"),
        "codebase-memory-mcp": probe_tool("codebase-memory-mcp"),
        "serena": probe_tool("serena"),
    }
    return {
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "cpu_model": cpu_model,
        "cpu_count": os.cpu_count(),
        "mem_gb": mem_gb,
        "spoor_version": spoor_ver,
        "python": platform.python_version(),
        "rivals": rivals,
    }


class McpClient:
    def __init__(self, spoor, cwd, env):
        self.proc = subprocess.Popen(
            [spoor, "mcp"],
            cwd=cwd,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        self.rid = 0
        self.call("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "bench-v03", "version": "1"},
        })
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()
        listing = self.call("tools/list", {})
        self.raw_tools = listing.get("tools", [])
        self.tools = {t["name"]: t for t in self.raw_tools}
        self.schema_bytes = len(json.dumps(self.raw_tools).encode("utf-8"))
        self.schema_tokens = toks(self.schema_bytes)

    def call(self, method, params):
        self.rid += 1
        req = {"jsonrpc": "2.0", "id": self.rid, "method": method, "params": params}
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                err = ""
                try:
                    err = self.proc.stderr.read()
                except Exception:
                    pass
                raise RuntimeError(f"MCP server closed during {method}: {err}")
            msg = json.loads(line)
            if msg.get("id") == self.rid:
                if "error" in msg:
                    raise RuntimeError(f"MCP {method} error: {msg['error']}")
                return msg["result"]

    def tool(self, name, args):
        t0 = time.perf_counter()
        res = self.call("tools/call", {"name": name, "arguments": args})
        ms = (time.perf_counter() - t0) * 1000.0
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        is_err = bool(res.get("isError", False))
        nb = len(text.encode("utf-8"))
        return {"text": text, "bytes": nb, "tokens": toks(nb), "ms": ms, "is_error": is_err}

    def close(self):
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def make_polyglot_corpus(root, n_files):
    """Generate a deterministic n_files polyglot repo (.py/.rs/.ts/.go/.java)."""
    os.makedirs(os.path.join(root, ".git"), exist_ok=True)
    with open(os.path.join(root, ".gitignore"), "w") as fh:
        fh.write("gen_ignored/\n*.log\n.spoor/\n.tgrep/\n")
    mods = [f"mod_{m:02d}" for m in range(35 if n_files >= 35 else max(1, n_files))]
    for m in mods:
        os.makedirs(os.path.join(root, m), exist_ok=True)

    needle_stride = max(1, n_files // 5)
    exts = (".py", ".rs", ".ts", ".go", ".java")
    for i in range(n_files):
        m = mods[i % len(mods)]
        nxt = mods[(i + 1) % len(mods)]
        idx_in_m = i // len(mods)
        ext = exts[i % len(exts)]
        needle = 'ZQX_NEEDLE_SYMBOL' if (i % needle_stride == 0) else ""
        handler = (i % 50 == 0)
        p = os.path.join(root, m, f"f_{idx_in_m:03d}{ext}")

        if ext == ".py":
            body = (
                f"# module {i} - copyright 2024, rev 1234\n"
                f"from {nxt}.f_{idx_in_m:03d} import helper_{i % 50}\n\n"
                f"def compute_total(a, b):\n"
                f"    return a + b * 2\n\n"
                f"def fn_{i}(x):\n"
                f"    return compute_total(helper_{i % 50}(x), {i})\n\n"
                f"def helper_{i % 50}(v):\n"
                f"    return v * 2\n"
            )
            if handler:
                body += "\ndef special_handler(req):\n    return 42\n"
            if needle:
                body += f'\nNEEDLE = "{needle}"\n'
        elif ext == ".rs":
            body = (
                f"// module {i} - copyright 2024, rev 1234\n"
                f"pub fn compute_total(a: u64, b: u64) -> u64 {{ a + b * 2 }}\n\n"
                f"pub fn fn_{i}(x: u64) -> u64 {{\n"
                f"    compute_total(helper_{i % 50}(x), {i})\n"
                f"}}\n\n"
                f"pub fn helper_{i % 50}(v: u64) -> u64 {{ v * 2 }}\n"
            )
            if handler:
                body += "\npub fn special_handler() -> u64 { 42 }\n"
            if needle:
                body += f'\npub const NEEDLE: &str = "{needle}";\n'
        elif ext == ".ts":
            body = (
                f"// module {i} - copyright 2024, rev 1234\n"
                f"export function compute_total(a: number, b: number): number {{ return a + b * 2; }}\n\n"
                f"export function fn_{i}(x: number): number {{\n"
                f"  return compute_total(helper_{i % 50}(x), {i});\n"
                f"}}\n\n"
                f"export function helper_{i % 50}(v: number): number {{ return v * 2; }}\n"
            )
            if handler:
                body += "\nexport function special_handler(): number { return 42; }\n"
            if needle:
                body += f'\nexport const NEEDLE = "{needle}";\n'
        elif ext == ".go":
            body = (
                f"// module {i} - copyright 2024, rev 1234\n"
                f"package {m}\n\n"
                f"func compute_total(a, b int) int {{ return a + b*2 }}\n\n"
                f"func fn_{i}(x int) int {{\n"
                f"    return compute_total(helper_{i % 50}(x), {i})\n"
                f"}}\n\n"
                f"func helper_{i % 50}(v int) int {{ return v * 2 }}\n"
            )
            if handler:
                body += "\nfunc special_handler() int { return 42 }\n"
            if needle:
                body += f'\nconst Needle = "{needle}"\n'
        else:
            p = os.path.join(root, m, f"Mod{idx_in_m:03d}.java")
            body = (
                f"// module {i} - copyright 2024, rev 1234\n"
                f"package {m};\n\n"
                f"public class Mod{idx_in_m:03d} {{\n"
                f"    public int compute_total(int a, int b) {{ return a + b * 2; }}\n"
                f"    public int fn_{i}(int x) {{ return compute_total(helper_{i % 50}(x), {i}); }}\n"
                f"    public int helper_{i % 50}(int v) {{ return v * 2; }}\n"
            )
            if handler:
                body += "    public int special_handler() { return 42; }\n"
            if needle:
                body += f'    public static final String NEEDLE = "{needle}";\n'
            body += "}\n"

        if i % 2 == 0 and ext != ".java":
            body += f"// def fake_{i}(x): comment line\n"
        with open(p, "w") as fh:
            fh.write(body)

    # Ignored file containing needle (verifies .gitignore parity).
    os.makedirs(os.path.join(root, "gen_ignored"), exist_ok=True)
    with open(os.path.join(root, "gen_ignored", "skip.rs"), "w") as fh:
        fh.write("// ZQX_NEEDLE_SYMBOL ignored\n")

    return {"files": n_files, "needle_stride": needle_stride}


def add_eval_fixtures(repo):
    """Add deterministic graph/read/edit/dangling fixtures without polluting large7k search queries."""
    os.makedirs(os.path.join(repo, "src"), exist_ok=True)
    os.makedirs(os.path.join(repo, "pkg"), exist_ok=True)
    with open(os.path.join(repo, "src", "core.py"), "w") as fh:
        fh.write(
            "def core_leaf(x):\n"
            "    return x + 1\n\n"
            "def unused_helper():\n"
            "    return 0\n\n"
            "def expr_probe():\n"
            "    a = EVAL_ALPHA\n"
            "    b = EVAL_BETA\n"
            "    return (a, b)\n"
        )
    with open(os.path.join(repo, "src", "mid.py"), "w") as fh:
        fh.write(
            "from src.core import core_leaf\n\n"
            "def mid_step(x):\n"
            "    return core_leaf(x)\n"
        )
    with open(os.path.join(repo, "src", "api.py"), "w") as fh:
        fh.write(
            "from src.mid import mid_step\n\n"
            "def main():\n"
            "    return mid_step(5)\n"
        )
    with open(os.path.join(repo, "src", "multi.rs"), "w") as fh:
        fh.write("header line\nSPAN_START\nSPAN_END\nfooter line\n")
    with open(os.path.join(repo, "src", "excl.py"), "w") as fh:
        fh.write("# EXCLUDE_ME\nA = EVAL_ALPHA\nB = EVAL_BETA\n")
    with open(os.path.join(repo, "pkg", "cyc_a.py"), "w") as fh:
        fh.write("from pkg.cyc_b import b_fn\ndef a_fn():\n    return b_fn()\n")
    with open(os.path.join(repo, "pkg", "cyc_b.py"), "w") as fh:
        fh.write("from pkg.cyc_a import a_fn\ndef b_fn():\n    return a_fn()\n")
    with open(os.path.join(repo, "src", "Svc.java"), "w") as fh:
        fh.write(
            "package src;\n"
            "public interface Runner { int run(int x); }\n"
            "public class Svc implements Runner {\n"
            "    public int run(int x) { return helper(x); }\n"
            "    private int helper(int v) { return v * 2; }\n"
            "}\n"
        )
    with open(os.path.join(repo, "src", "legacy_util.py"), "w") as fh:
        fh.write("def old_helper():\n    return 42\n")
    with open(os.path.join(repo, "src", "keep.py"), "w") as fh:
        fh.write(
            "from src.legacy_util import old_helper\n"
            "# legacy_util old_helper comment only\n"
            'MSG = "old_helper legacy_util string only"\n'
            "def run_keep():\n"
            "    return old_helper()\n"
        )
    with open(os.path.join(repo, "src", "rename_target.py"), "w") as fh:
        fh.write("def calc_bonus(n):\n    return n * 3\n\ndef call_bonus():\n    return calc_bonus(7)\n")
    with open(os.path.join(repo, "src", "rename_caller.py"), "w") as fh:
        fh.write("from src.rename_target import calc_bonus\n\ndef use_bonus():\n    return calc_bonus(9)\n")


def find_index_dir(cache_dir, repo):
    local = os.path.join(repo, ".spoor")
    if os.path.isdir(local) and os.path.exists(os.path.join(local, "base.bgi")):
        return local
    for dirpath, _, filenames in os.walk(cache_dir):
        if "base.bgi" in filenames:
            return dirpath
    return None


def daemon_rss_kb(spoor, env):
    rc, out, _, _ = timed([spoor, "daemon", "status"], env=env)
    if rc != 0:
        return None
    for tok in out.replace(",", " ").split():
        if tok.isdigit():
            pid = int(tok)
            status_path = f"/proc/{pid}/status"
            if os.path.exists(status_path):
                rss = anon = None
                with open(status_path) as fh:
                    for line in fh:
                        if line.startswith("VmRSS:"):
                            rss = int(line.split()[1])
                        elif line.startswith("RssAnon:"):
                            anon = int(line.split()[1])
                return {"pid": pid, "vm_rss_kb": rss, "rss_anon_kb": anon}
            break
    return None


def run_axis1(spoor, env, corpora, rivals, runs):
    print("\n=== Axis 1: Search, Scan & find_files ===", flush=True)
    have_rg = rivals["rg"]["installed"]
    have_bgrep = rivals["bgrep"]["installed"]
    have_tgrep = rivals["tgrep"]["installed"]
    have_fd = rivals["fd"]["installed"]
    have_bfd = rivals["bfd"]["installed"]
    have_find = rivals["find"]["installed"]

    queries = [
        ("Q1_needle", "ZQX_NEEDLE_SYMBOL", ["-F"]),
        ("Q2_regex", r"(def|fn|function|func) [a-z_]+_handler", []),
        ("Q3_broad", "compute_total", ["-F"]),
        ("Q4_nolit", r"[0-9]{4}", []),
        ("Q5_zero", "// def fake(", ["-F"]),
    ]

    results = {"corpora": {}, "find_files": {}, "json_tokens": {}, "rivals_skipped": []}
    for rname in ("bgrep", "tgrep", "fd", "bfd"):
        if not rivals[rname]["installed"]:
            results["rivals_skipped"].append(rname)

    for label, repo in corpora.items():
        # Index once (cold build timed in Axis 2 for large7k; here we ensure indexed + warm daemon).
        rc, _, err, idx_ms = timed([spoor, "index", repo], env=env)
        assert rc == 0, f"spoor index failed on {label}: {err}"
        # Warm daemon attach.
        timed([spoor, "search", "-l", "ZQX_NEEDLE_SYMBOL", repo], env=env)

        rows = []
        for qid, pat, extra in queries:
            row = {"id": qid, "pattern": pat, "modes": {}}
            # -l mode (uncapped so file counts match rg -l apples-to-apples)
            for mlabel, mflags in [("spoor_daemon", []), ("spoor_disk", ["--no-daemon"]), ("spoor_scan", ["--scan"])]:
                r = median_cli([spoor, "search", "-l", "--max-files", "0", "--budget", "0", *extra, *mflags, "--", pat, repo], env=env, runs=runs)
                row["modes"][mlabel] = {k: v for k, v in r.items() if k != "out"}
            if have_rg:
                rg_args = ["rg", "-l", *extra, "--", pat, repo]
                r = median_cli(rg_args, env=env, runs=runs)
                row["modes"]["rg"] = {k: v for k, v in r.items() if k != "out"}
            else:
                row["modes"]["rg"] = {"status": "not installed"}
            if have_bgrep:
                r = median_cli(["bgrep", "-l", *extra, "--", pat, repo], env=env, runs=runs)
                row["modes"]["bgrep"] = {k: v for k, v in r.items() if k != "out"}
            if have_tgrep:
                r = median_cli(["tgrep", "-l", *extra, "--", pat, repo], env=env, runs=runs)
                row["modes"]["tgrep"] = {k: v for k, v in r.items() if k != "out"}

            # Full output on Q1 and Q2 (default spoor JSON v2 budget vs rg -n)
            if qid in ("Q1_needle", "Q2_regex"):
                row["full"] = {}
                r_full = median_cli([spoor, "search", *extra, "--json", "--", pat, repo], env=env, runs=min(runs, 5))
                row["full"]["spoor_daemon_json"] = {k: v for k, v in r_full.items() if k != "out"}
                if have_rg:
                    r_rg = median_cli(["rg", "-n", *extra, "--", pat, repo], env=env, runs=min(runs, 5))
                    row["full"]["rg_n"] = {k: v for k, v in r_rg.items() if k != "out"}
            rows.append(row)
            dm = row["modes"]["spoor_daemon"]["median_ms"]
            dk = row["modes"]["spoor_disk"]["median_ms"]
            sc = row["modes"]["spoor_scan"]["median_ms"]
            rg_s = f"{row['modes']['rg']['median_ms']}ms(files={row['modes']['rg'].get('lines', 0)})" if have_rg else "n/a"
            print(f"  [{label}] {qid:10} (-l): daemon={dm}ms disk={dk}ms scan={sc}ms rg={rg_s} spoor_files={row['modes']['spoor_daemon'].get('lines', 0)}", flush=True)

        results["corpora"][label] = {"index_ms": round(idx_ms, 2), "queries": rows}

        # find_files benchmark (zero-walk RAM vs fd/bfd/find)
        ff = {}
        r_sf = median_cli([spoor, "files", "f_00", repo, "--max-files", "0"], env=env, runs=runs)
        ff["spoor_files_ram"] = {k: v for k, v in r_sf.items() if k != "out"}
        if have_fd:
            r_fd = median_cli(["fd", "f_00", repo], env=env, runs=runs)
            ff["fd"] = {k: v for k, v in r_fd.items() if k != "out"}
        else:
            ff["fd"] = {"status": "not installed"}
        if have_bfd:
            r_bfd = median_cli(["bfd", "f_00", repo], env=env, runs=runs)
            ff["bfd"] = {k: v for k, v in r_bfd.items() if k != "out"}
        else:
            ff["bfd"] = {"status": "not installed"}
        if have_find:
            r_fn = median_cli(["find", repo, "-name", "*f_00*", "-not", "-path", "*/gen_ignored/*"], env=env, runs=runs)
            ff["find"] = {k: v for k, v in r_fn.items() if k != "out"}
        results["find_files"][label] = ff
        print(f"  [{label}] find_files: spoor={ff['spoor_files_ram']['median_ms']}ms find={ff.get('find', {}).get('median_ms', 'n/a')}ms fd={'n/a' if not have_fd else ff['fd']['median_ms']}", flush=True)

    # JSON v2 vs v1 vs rg -n bytes/tokens on large7k
    big_label = "large7k" if "large7k" in corpora else next(iter(corpora))
    big_repo = corpora[big_label]
    tok_rows = []
    for tid, pat, extra in [
        ("needle_ZQX", "ZQX_NEEDLE_SYMBOL", ["-F"]),
        ("regex_handler", r"(def|fn|function|func) [a-z_]+_handler", []),
        ("broad_helper_10", "helper_10", ["-F"]),
    ]:
        r_v2 = median_cli([spoor, "search", *extra, "--json", "--schema", "v2", "--", pat, big_repo], env=env, runs=3)
        r_v1 = median_cli([spoor, "search", *extra, "--json", "--schema", "v1", "--", pat, big_repo], env=env, runs=3)
        entry = {
            "id": tid,
            "pattern": pat,
            "v2_bytes": r_v2["bytes"],
            "v2_tokens": r_v2["tokens"],
            "v2_ms": r_v2["median_ms"],
            "v1_bytes": r_v1["bytes"],
            "v1_tokens": r_v1["tokens"],
            "v1_ms": r_v1["median_ms"],
        }
        if have_rg:
            r_rg = median_cli(["rg", "-n", *extra, "--", pat, big_repo], env=env, runs=3)
            entry["rg_bytes"] = r_rg["bytes"]
            entry["rg_tokens"] = r_rg["tokens"]
            entry["rg_ms"] = r_rg["median_ms"]
        if r_v1["bytes"] > 0:
            entry["v2_vs_v1_pct"] = round(100.0 * (r_v2["bytes"] - r_v1["bytes"]) / r_v1["bytes"], 1)
        tok_rows.append(entry)
        print(f"  [tokens/{big_label}] {tid:16}: v2={entry['v2_bytes']}B({entry['v2_tokens']}t) vs v1={entry['v1_bytes']}B({entry['v1_tokens']}t) ({entry.get('v2_vs_v1_pct', 0):+.1f}%) vs rg={entry.get('rg_bytes', 'n/a')}B", flush=True)
    results["json_tokens"] = {"corpus": big_label, "rows": tok_rows}
    return results


def run_axis2(spoor, tmp, env_base, repo7k, runs):
    print("\n=== Axis 2: Code Graph, Indexing & Live Consistency (0 LLM tokens) ===", flush=True)
    # Isolated cache & runtime so cold single-pass build is measured cleanly.
    sub_tmp = os.path.join(tmp, "axis2_cold")
    rt = os.path.join(sub_tmp, "rt")
    ca = os.path.join(sub_tmp, "ca")
    os.makedirs(rt, exist_ok=True)
    os.makedirs(ca, exist_ok=True)
    env = {**env_base, "SPOOR_RUNTIME_DIR": rt, "SPOOR_CACHE_DIR": ca, "XDG_RUNTIME_DIR": rt, "XDG_CACHE_HOME": ca}
    try:
        rc, out, err, cold_ms = timed([spoor, "index", repo7k], env=env)
        assert rc == 0, f"cold index failed: {err}"
        local_spoor = os.path.join(repo7k, ".spoor")
        zero_git_pollution = not os.path.exists(local_spoor)

        idx_dir = find_index_dir(ca, repo7k)
        assert idx_dir is not None, "could not locate user-cache index dir"
        base_b = os.path.getsize(os.path.join(idx_dir, "base.bgi"))
        graph_p = os.path.join(idx_dir, "graph.bgi")
        graph_b = os.path.getsize(graph_p) if os.path.exists(graph_p) else 0
        delta_p = os.path.join(idx_dir, "delta.bgi")
        delta_b = os.path.getsize(delta_p) if os.path.exists(delta_p) else 0
        gdelta_p = os.path.join(idx_dir, "graph_delta.bgi")
        gdelta_b = os.path.getsize(gdelta_p) if os.path.exists(gdelta_p) else 0
        total_b = base_b + graph_b + delta_b + gdelta_b
        rss = daemon_rss_kb(spoor, env)

        # Warm persistent MCP query latencies
        mcp = McpClient(spoor, repo7k, env)
        latencies = {}
        try:
            has_graph_tool = "graph" in mcp.tools
            g_calls = [
                ("explore", "graph" if has_graph_tool else "explore",
                 {"mode": "explore", "target": "fn_100", "path": repo7k, "json": True} if has_graph_tool
                 else {"name": "fn_100", "path": repo7k, "json": True}),
                ("impact", "graph", {"mode": "impact", "target": "helper_10", "hops": 2, "path": repo7k, "json": True}),
                ("call_path", "graph", {"mode": "call_path", "target": "fn_100", "to": "helper_0", "path": repo7k, "json": True}),
                ("file_deps_cycles", "graph", {"mode": "file_deps", "deps_mode": "cycles", "path": repo7k, "json": True}),
                ("dead_code", "graph", {"mode": "dead_code", "path": repo7k, "json": True}),
                ("arch_map", "graph", {"mode": "arch_map", "path": repo7k, "json": True}),
            ]
            for label, tname, targs in g_calls:
                if tname not in mcp.tools:
                    latencies[label] = {"ok": False, "error": f"tool {tname} absent"}
                    continue
                wr = mcp.tool(tname, targs)  # warmup
                times, last = [], wr
                for _ in range(runs):
                    r = mcp.tool(tname, targs)
                    times.append(r["ms"])
                    last = r
                latencies[label] = {
                    "ok": not last["is_error"],
                    "first_call_ms": round(wr["ms"], 2),
                    "median_ms": round(statistics.median(times), 2),
                    "min_ms": round(min(times), 2),
                    "max_ms": round(max(times), 2),
                    "bytes": last["bytes"],
                    "tokens": last["tokens"],
                }
                print(f"  [graph/large7k] {label:18}: first={latencies[label]['first_call_ms']}ms median={latencies[label]['median_ms']}ms ({last['bytes']}B, ok={not last['is_error']})", flush=True)
        finally:
            mcp.close()

        # Parallel status timing
        st_r = median_cli([spoor, "status", repo7k], env=env, runs=3)

        # PipesHub-style 7-mutation incremental consistency test
        mut_repo = os.path.join(sub_tmp, "mut_repo")
        os.makedirs(os.path.join(mut_repo, "src"))
        os.makedirs(os.path.join(mut_repo, "pkg"))
        with open(os.path.join(mut_repo, "src", "core.py"), "w") as fh:
            fh.write("def core_leaf(x):\n    return x + 1\n\ndef unused_helper():\n    return 0\n")
        with open(os.path.join(mut_repo, "src", "mid.py"), "w") as fh:
            fh.write("from src.core import core_leaf\ndef mid_step(x):\n    return core_leaf(x)\n")
        with open(os.path.join(mut_repo, "src", "api.py"), "w") as fh:
            fh.write("from src.mid import mid_step\ndef main():\n    return mid_step(5)\n")
        with open(os.path.join(mut_repo, "pkg", "cyc_a.py"), "w") as fh:
            fh.write("from pkg.cyc_b import b_fn\ndef a_fn():\n    return b_fn()\n")
        with open(os.path.join(mut_repo, "pkg", "cyc_b.py"), "w") as fh:
            fh.write("from pkg.cyc_a import a_fn\ndef b_fn():\n    return a_fn()\n")
        for i in range(15):
            with open(os.path.join(mut_repo, "src", f"bulk_{i}.py"), "w") as fh:
                fh.write(f"def bulk_fn_{i}():\n    return {i}\n")

        assert timed([spoor, "index", mut_repo], env=env)[0] == 0
        # Attach watcher via an initial graph query
        assert timed([spoor, "explore", "core_leaf", mut_repo, "--graph", "--json"], env=env)[0] == 0

        # Apply the 7 PipesHub mutations
        # 1. 15-file edit/rename
        for i in range(15):
            with open(os.path.join(mut_repo, "src", f"bulk_{i}.py"), "w") as fh:
                fh.write(f"def bulk_v2_{i}(a):\n    return a + {i}\n")
        # 2. Delete a file
        os.remove(os.path.join(mut_repo, "src", "bulk_0.py"))
        # 3. Move file + update importer
        shutil.move(os.path.join(mut_repo, "src", "mid.py"), os.path.join(mut_repo, "src", "middle.py"))
        with open(os.path.join(mut_repo, "src", "api.py"), "w") as fh:
            fh.write("from src.middle import mid_step\ndef main():\n    return mid_step(5)\n")
        # 4. Add new feature file + caller
        with open(os.path.join(mut_repo, "src", "feat.py"), "w") as fh:
            fh.write("from src.middle import mid_step\ndef feat_run():\n    return mid_step(9)\n")
        # 5. Remove method & change signature
        with open(os.path.join(mut_repo, "src", "core.py"), "w") as fh:
            fh.write("def core_leaf(x, y):\n    return x + y\n")
        # 6. Empty a file
        with open(os.path.join(mut_repo, "pkg", "cyc_b.py"), "w") as fh:
            fh.write("")
        # 7. Move with re-export wrapper
        os.makedirs(os.path.join(mut_repo, "src", "sub"))
        with open(os.path.join(mut_repo, "src", "sub", "real_core.py"), "w") as fh:
            fh.write("def exported_new():\n    return 7\n")
        with open(os.path.join(mut_repo, "src", "reexp.py"), "w") as fh:
            fh.write("from src.sub.real_core import exported_new\n")

        time.sleep(0.25)

        def jrun(args):
            rc, o, e, _ = timed([spoor, *args], env=env)
            return json.loads(o) if rc == 0 and o.strip().startswith("{") else {"_rc": rc, "_err": e}

        live_sym = jrun(["changes", "--mode", "symbols", mut_repo, "--json"])
        live_path = jrun(["path", "main", "core_leaf", mut_repo, "--json"])
        live_feat = jrun(["explore", "feat_run", mut_repo, "--graph", "--json"])
        live_bulk = jrun(["explore", "bulk_v2_1", mut_repo, "--graph", "--json"])
        live_old_bulk0 = jrun(["explore", "bulk_v2_0", mut_repo, "--graph", "--json"])
        live_cyc = jrun(["deps", mut_repo, "--mode", "cycles", "--json"])
        live_reexp = jrun(["explore", "exported_new", mut_repo, "--graph", "--json"])

        # Clean rebuild parity comparison
        assert timed([spoor, "index", mut_repo, "--rebuild"], env=env)[0] == 0
        time.sleep(0.1)
        reb_path = jrun(["path", "main", "core_leaf", mut_repo, "--json"])
        reb_feat = jrun(["explore", "feat_run", mut_repo, "--graph", "--json"])
        reb_cyc = jrun(["deps", mut_repo, "--mode", "cycles", "--json"])
        reb_reexp = jrun(["explore", "exported_new", mut_repo, "--graph", "--json"])

        added = {d["name"] for d in live_sym.get("added", [])}
        deleted = {d["name"] for d in live_sym.get("deleted", [])}
        sig_changed = {d["name"] for d in live_sym.get("signature_changed", [])}

        muts = {
            "1_15_file_rename": len(live_bulk.get("definitions", [])) == 1 and "bulk_v2_1" in added,
            "2_deleted_file": len(live_old_bulk0.get("definitions", [])) == 0 and "bulk_fn_0" in deleted,
            "3_move_plus_importer": (live_path.get("found"), live_path.get("hops")) == (reb_path.get("found"), reb_path.get("hops")) == (True, 2),
            "4_new_feature_caller": len(live_feat.get("definitions", [])) == len(reb_feat.get("definitions", [])) == 1 and "feat_run" in added,
            "5_removed_method_sig_change": "unused_helper" in deleted and "core_leaf" in sig_changed,
            "6_emptied_file_cycle_cleared": "b_fn" in deleted and live_cyc.get("cycles") == reb_cyc.get("cycles") == [],
            "7_move_reexport_wrapper": len(live_reexp.get("definitions", [])) == len(reb_reexp.get("definitions", [])) == 1 and "exported_new" in added,
        }
        score = sum(1 for v in muts.values() if v)
        print(f"  [graph/large7k] cold_build={cold_ms:.1f}ms base={base_b}B graph={graph_b}B total={total_b}B ({total_b/(1024*1024):.2f}MB) zero_git_pollution={zero_git_pollution}", flush=True)
        print(f"  [graph/mut7] consistency={score}/7 {muts}", flush=True)

        return {
            "llm_tokens": 0,
            "cold_build_ms": round(cold_ms, 2),
            "zero_git_pollution": zero_git_pollution,
            "index_bytes": {
                "base_bgi": base_b,
                "graph_bgi": graph_b,
                "delta_bgi": delta_b,
                "graph_delta_bgi": gdelta_b,
                "total_bytes": total_b,
                "total_mb": round(total_b / (1024 * 1024), 2),
            },
            "guardrails": {
                "size_le_25mb": total_b <= 25 * 1024 * 1024,
                "cold_build_le_2000ms": cold_ms <= 2000.0,
                "queries_lt_5ms": all(v.get("ok") and v.get("median_ms", 999) < 5.0 for v in latencies.values()),
            },
            "status_median_ms": st_r["median_ms"],
            "daemon_rss": rss,
            "warm_mcp_queries": latencies,
            "mutations_7": {"score": f"{score}/7", "passed": score, "total": 7, "checks": muts},
        }
    finally:
        timed([spoor, "daemon", "stop"], env=env)
        shutil.rmtree(sub_tmp, ignore_errors=True)


def pick_key(props, *candidates):
    for c in candidates:
        if c in props:
            return c
    return None


def make_edit_args(schema_props, **semantic):
    """Map logical edit_code arguments onto the exposed schema properties."""
    mapping = {
        "mode": ("mode", "operation", "action", "op"),
        "path": ("path", "file", "file_path"),
        "symbol": ("symbol", "name", "target", "old_name"),
        "new_name": ("new_name", "to", "replacement", "new_symbol"),
        "expected_hash": ("expected_hash", "content_hash", "hash"),
        "dry_run": ("dry_run",),
        "confirm": ("confirm", "apply"),
        "content": ("content", "new_body", "body", "replacement", "code"),
        "pattern": ("pattern", "find", "old_text", "old"),
    }
    out = {}
    for sem_k, val in semantic.items():
        if val is None:
            continue
        real_k = pick_key(schema_props, *mapping.get(sem_k, (sem_k,)))
        if real_k:
            out[real_k] = val
    return out


def run_axis3(spoor, tmp, env_base, skip_edits):
    print("\n=== Axis 3: Structured Edits & Deletion Safety ===", flush=True)
    if skip_edits:
        print("  skipped (--skip-edits)", flush=True)
        return {"status": "skipped", "reason": "--skip-edits"}

    sub_tmp = os.path.join(tmp, "axis3")
    rt = os.path.join(sub_tmp, "rt")
    ca = os.path.join(sub_tmp, "ca")
    repo = os.path.join(sub_tmp, "repo")
    os.makedirs(rt, exist_ok=True)
    os.makedirs(ca, exist_ok=True)
    os.makedirs(repo, exist_ok=True)
    add_eval_fixtures(repo)
    env = {**env_base, "SPOOR_RUNTIME_DIR": rt, "SPOOR_CACHE_DIR": ca, "XDG_RUNTIME_DIR": rt, "XDG_CACHE_HOME": ca}
    try:
        assert timed([spoor, "index", repo], env=env)[0] == 0
        mcp = McpClient(spoor, repo, env)
        try:
            if "edit_code" not in mcp.tools:
                print("  skipped (edit_code tool not exposed)", flush=True)
                return {"status": "skipped", "reason": "edit_code tool not exposed"}

            props = mcp.tools["edit_code"].get("inputSchema", {}).get("properties", {})
            target_file = os.path.join(repo, "src", "rename_target.py")
            caller_file = os.path.join(repo, "src", "rename_caller.py")
            orig_target = open(target_file).read()
            orig_caller = open(caller_file).read()
            whole_rewrite_tokens = toks(len((orig_target + orig_caller).encode("utf-8")))

            # 1. rename_symbol dry_run (Edit Plan, zero mutation)
            dr_args = make_edit_args(props, mode="rename_symbol", path=repo, symbol="calc_bonus", new_name="compute_bonus", dry_run=True)
            dr = mcp.tool("edit_code", dr_args)
            unchanged_after_dry = open(target_file).read() == orig_target and open(caller_file).read() == orig_caller

            # 2. rename_symbol apply
            ap_args = make_edit_args(props, mode="rename_symbol", path=repo, symbol="calc_bonus", new_name="compute_bonus", dry_run=False, confirm=True)
            ap = mcp.tool("edit_code", ap_args)
            renamed_ok = (not ap["is_error"]) and ("compute_bonus" in open(target_file).read()) and ("compute_bonus" in open(caller_file).read())

            # 3. read_code -> edit_symbol with expected_hash
            rd = mcp.tool("read_code", {"path": target_file, "symbol": "compute_bonus", "json": True})
            chash = None
            try:
                chash = json.loads(rd["text"]).get("content_hash")
            except Exception:
                pass
            es_orig = open(target_file).read()
            es_body = "def compute_bonus(n):\n    return n * 4\n"
            es_args = make_edit_args(props, mode="edit_symbol", path=target_file, symbol="compute_bonus", content=es_body, expected_hash=chash, dry_run=False)
            es = mcp.tool("edit_code", es_args)
            edit_sym_ok = (not es["is_error"]) and ("n * 4" in open(target_file).read())

            # 4. Atomic rollback on stale hash
            before_rb = open(target_file).read()
            rb_args = make_edit_args(props, mode="edit_symbol", path=target_file, symbol="compute_bonus", content="def compute_bonus(n):\n    return -1\n", expected_hash="0000000000000000", dry_run=False)
            rb = mcp.tool("edit_code", rb_args)
            rollback_ok = rb["is_error"] and open(target_file).read() == before_rb

            # 5. Deletion safety / Dangling Reference detection
            os.remove(os.path.join(repo, "src", "legacy_util.py"))
            time.sleep(0.2)
            dg = mcp.tool("workspace_changes", {"mode": "dangling", "path": repo, "removed_defs": ["old_helper"], "json": True})
            dangling_ok = False
            if not dg["is_error"]:
                try:
                    hits = json.loads(dg["text"]).get("dangling", [])
                    dangling_ok = any("keep.py" in h.get("file", "") and h.get("line") == 1 for h in hits) and not any(h.get("line") in (2, 3) for h in hits)
                except Exception:
                    dangling_ok = False

            res = {
                "status": "measured",
                "rename_dry_run": {"ok": (not dr["is_error"]) and unchanged_after_dry, "ms": round(dr["ms"], 2), "tokens": dr["tokens"], "unchanged_on_disk": unchanged_after_dry},
                "rename_apply": {"ok": renamed_ok, "ms": round(ap["ms"], 2), "tokens": ap["tokens"], "whole_file_rewrite_tokens": whole_rewrite_tokens},
                "edit_symbol": {"ok": edit_sym_ok, "ms": round(es["ms"], 2), "tokens": es["tokens"], "whole_file_rewrite_tokens": toks(len(es_orig.encode("utf-8")))},
                "atomic_rollback": {"ok": rollback_ok, "ms": round(rb["ms"], 2), "refused_stale_hash": rb["is_error"], "bytes_preserved": open(target_file).read() == before_rb},
                "deletion_dangling_detection": {"ok": dangling_ok, "ms": round(dg["ms"], 2), "tokens": dg["tokens"]},
            }
            print(f"  dry_run={res['rename_dry_run']['ok']} ({res['rename_dry_run']['ms']}ms) apply={res['rename_apply']['ok']} ({res['rename_apply']['ms']}ms) edit_sym={res['edit_symbol']['ok']} rollback={res['atomic_rollback']['ok']} dangling={res['deletion_dangling_detection']['ok']}", flush=True)
            return res
        finally:
            mcp.close()
    finally:
        timed([spoor, "daemon", "stop"], env=env)
        shutil.rmtree(sub_tmp, ignore_errors=True)


def run_axis4(spoor, tmp, env_base, skip_edits, post_consolidate):
    print("\n=== Axis 4: 15-Task MCP Deterministic Eval ===", flush=True)
    sub_tmp = os.path.join(tmp, "axis4")
    rt = os.path.join(sub_tmp, "rt")
    ca = os.path.join(sub_tmp, "ca")
    repo = os.path.join(sub_tmp, "eval_repo")
    os.makedirs(rt, exist_ok=True)
    os.makedirs(ca, exist_ok=True)
    make_polyglot_corpus(repo, 200)
    add_eval_fixtures(repo)
    env = {**env_base, "SPOOR_RUNTIME_DIR": rt, "SPOOR_CACHE_DIR": ca, "XDG_RUNTIME_DIR": rt, "XDG_CACHE_HOME": ca}
    try:
        assert timed([spoor, "index", repo], env=env)[0] == 0
        mcp = McpClient(spoor, repo, env)
        try:
            tool_count = len(mcp.raw_tools)
            tool_names = sorted(mcp.tools.keys())
            if post_consolidate and tool_count != 7:
                raise RuntimeError(f"--post-consolidate requires exactly 7 MCP tools, got {tool_count}: {tool_names}")

            has_graph = "graph" in mcp.tools
            has_edit = ("edit_code" in mcp.tools) and (not skip_edits)

            def call_graph_or(legacy, g_args, l_args):
                if has_graph and (post_consolidate or legacy not in mcp.tools):
                    return mcp.tool("graph", g_args)
                return mcp.tool(legacy, l_args)

            tasks = []

            def run_task(tid, desc, fn, skip_reason=None):
                if skip_reason:
                    tasks.append({"id": tid, "desc": desc, "status": "skipped", "reason": skip_reason, "calls": 0, "bytes": 0, "tokens": 0, "ms": 0.0})
                    return None
                r, ok = fn()
                tasks.append({
                    "id": tid,
                    "desc": desc,
                    "status": "pass" if ok else "fail",
                    "calls": 1,
                    "bytes": r["bytes"],
                    "tokens": r["tokens"],
                    "ms": round(r["ms"], 2),
                })
                return r

            # 1. search needle (v2 compact)
            run_task(1, "search needle (v2)", lambda: (lambda r: (r, (not r["is_error"]) and "ZQX_NEEDLE_SYMBOL" in r["text"] and '"spoor.search/v2"' in r["text"]))(
                mcp.tool("search_code", {"pattern": "ZQX_NEEDLE_SYMBOL", "path": repo, "fixed": True, "json": True})))
            # 2. search regex + glob
            run_task(2, "search regex + glob", lambda: (lambda r: (r, (not r["is_error"]) and "special_handler" in r["text"]))(
                mcp.tool("search_code", {"pattern": r"def [a-z_]+_handler", "path": repo, "globs": ["*.py"], "json": True})))
            # 3. search context -C 1
            run_task(3, "search context (-C 1)", lambda: (lambda r: (r, (not r["is_error"]) and '"ctx":true' in r["text"]))(
                mcp.tool("search_code", {"pattern": "SPAN_START", "path": repo, "globs": ["src/multi.rs"], "context": 1, "json": True})))
            # 4. search multiline -U
            run_task(4, "search multiline (-U)", lambda: (lambda r: (r, (not r["is_error"]) and "multi.rs" in r["text"]))(
                mcp.tool("search_code", {"pattern": r"SPAN_START\nSPAN_END", "path": repo, "multiline": True, "json": True})))
            # 5. search boolean expr
            run_task(5, "search boolean expr", lambda: (lambda r: (r, (not r["is_error"]) and "core.py" in r["text"] and "excl.py" not in r["text"]))(
                mcp.tool("search_code", {"expr": "EVAL_ALPHA AND EVAL_BETA NOT EXCLUDE_ME", "path": repo, "json": True})))
            # 6. search near-miss suggestion
            run_task(6, "search near-miss", lambda: (lambda r: (r, (not r["is_error"]) and "core_leaf" in r["text"]))(
                mcp.tool("search_code", {"pattern": "core_lefa", "path": repo, "json": True})))
            # 7. find_files glob/query
            run_task(7, "find_files (daemon RAM)", lambda: (lambda r: (r, (not r["is_error"]) and "src/core.py" in r["text"]))(
                mcp.tool("find_files", {"query": "core", "path": repo, "globs": ["*.py"], "json": True})))
            # 8. read_code symbol
            rd_holder = {}
            def t8():
                r = mcp.tool("read_code", {"path": os.path.join(repo, "src", "mid.py"), "symbol": "mid_step", "json": True})
                ok = (not r["is_error"]) and "def mid_step" in r["text"] and "content_hash" in r["text"]
                if ok:
                    try:
                        rd_holder["hash"] = json.loads(r["text"]).get("content_hash")
                    except Exception:
                        pass
                return r, ok
            run_task(8, "read_code (symbol + hash)", t8)
            # 9. graph explore
            run_task(9, "graph explore", lambda: (lambda r: (r, (not r["is_error"]) and "core_leaf" in r["text"]))(
                call_graph_or("explore", {"mode": "explore", "target": "core_leaf", "path": repo, "json": True}, {"name": "core_leaf", "path": repo, "json": True})))
            # 10. graph impact
            run_task(10, "graph impact (N-hop)", lambda: (lambda r: (r, (not r["is_error"]) and "mid_step" in r["text"] and "main" in r["text"]))(
                mcp.tool("graph", {"mode": "impact", "target": "core_leaf", "hops": 3, "path": repo, "json": True})))
            # 11. graph call_path
            run_task(11, "graph call_path", lambda: (lambda r: (r, (not r["is_error"]) and '"hops":2' in r["text"].replace(" ", "")))(
                mcp.tool("graph", {"mode": "call_path", "target": "main", "to": "core_leaf", "path": repo, "json": True})))
            # 12. graph file_deps cycles
            run_task(12, "graph file_deps (cycles)", lambda: (lambda r: (r, (not r["is_error"]) and "cyc_a.py" in r["text"] and "cyc_b.py" in r["text"]))(
                mcp.tool("graph", {"mode": "file_deps", "deps_mode": "cycles", "path": repo, "json": True})))
            # 13. workspace_changes dangling after delete
            os.remove(os.path.join(repo, "src", "legacy_util.py"))
            time.sleep(0.2)
            def t13():
                r = mcp.tool("workspace_changes", {"mode": "dangling", "path": repo, "removed_defs": ["old_helper"], "json": True})
                ok = False
                if not r["is_error"]:
                    try:
                        hits = json.loads(r["text"]).get("dangling", [])
                        ok = any("keep.py" in h.get("file", "") and h.get("line") == 1 for h in hits)
                    except Exception:
                        ok = False
                return r, ok
            run_task(13, "workspace_changes (dangling)", t13)

            # 14 & 15: edit_code tasks
            if not has_edit:
                reason = "--skip-edits" if skip_edits else "edit_code tool not exposed"
                run_task(14, "edit_code (rename dry-run)", None, skip_reason=reason)
                run_task(15, "edit_code (edit_symbol)", None, skip_reason=reason)
            else:
                eprops = mcp.tools["edit_code"].get("inputSchema", {}).get("properties", {})
                run_task(14, "edit_code (rename dry-run)", lambda: (lambda r: (r, not r["is_error"]))(
                    mcp.tool("edit_code", make_edit_args(eprops, mode="rename_symbol", path=repo, symbol="calc_bonus", new_name="compute_bonus", dry_run=True))))
                mpath = os.path.join(repo, "src", "mid.py")
                run_task(15, "edit_code (edit_symbol)", lambda: (lambda r: (r, not r["is_error"]))(
                    mcp.tool("edit_code", make_edit_args(eprops, mode="edit_symbol", path=mpath, symbol="mid_step", content="def mid_step(x):\n    return core_leaf(x + 1)\n", expected_hash=rd_holder.get("hash"), dry_run=False))))

            passed = sum(1 for t in tasks if t["status"] == "pass")
            failed = sum(1 for t in tasks if t["status"] == "fail")
            skipped = sum(1 for t in tasks if t["status"] == "skipped")
            call_count = sum(t["calls"] for t in tasks)
            output_bytes = sum(t["bytes"] for t in tasks)
            output_tokens = sum(t["tokens"] for t in tasks)
            total_ms = round(sum(t["ms"] for t in tasks), 2)
            print(f"  [mcp-eval] tools={tool_count} schema={mcp.schema_bytes}B({mcp.schema_tokens}t) pass={passed}/15 (fail={failed}, skipped={skipped}) out={output_tokens}t total_with_schema={output_tokens + mcp.schema_tokens}t time={total_ms}ms", flush=True)
            for t in tasks:
                print(f"    T{t['id']:02d} {t['desc']:28} {t['status']:7} {t['tokens']:5}t {t['ms']:6.2f}ms", flush=True)

            return {
                "post_consolidate": post_consolidate,
                "tool_count": tool_count,
                "tool_names": tool_names,
                "schema_bytes": mcp.schema_bytes,
                "schema_tokens": mcp.schema_tokens,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "total_tasks": 15,
                "calls": call_count,
                "output_bytes": output_bytes,
                "output_tokens": output_tokens,
                "total_tokens_with_schema": output_tokens + mcp.schema_tokens,
                "total_ms": total_ms,
                "tasks": tasks,
            }
        finally:
            mcp.close()
    finally:
        timed([spoor, "daemon", "stop"], env=env)
        shutil.rmtree(sub_tmp, ignore_errors=True)


def render_markdown(report):
    env = report["environment"]
    lines = []
    lines.append("### Environment & Installed Tools")
    lines.append("")
    lines.append(f"- **OS / Arch:** `{env['os']}`")
    lines.append(f"- **CPU / RAM:** `{env['cpu_model']}` ({env['cpu_count']} vCPUs), {env['mem_gb']} GiB RAM")
    lines.append(f"- **spoor:** `{env['spoor_version']}` (Python `{env['python']}`)")
    installed = [f"`{k}` ({v['version']})" for k, v in env["rivals"].items() if v["installed"]]
    absent = [f"`{k}`" for k, v in env["rivals"].items() if not v["installed"]]
    lines.append(f"- **Installed rivals:** {', '.join(installed) if installed else 'none'}")
    lines.append(f"- **Not installed (skipped):** {', '.join(absent) if absent else 'none'}")
    lines.append("")

    a1 = report["axis1"]
    lines.append("### Axis 1 — Search, Scan & `find_files` (median ms, uncapped `-l` mode)")
    lines.append("")
    lines.append("| Corpus | Query | `spoor` daemon | `spoor` disk | `spoor --scan` | `rg` | Files (`spoor` / `rg`) |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for cname, cdata in a1["corpora"].items():
        for q in cdata["queries"]:
            m = q["modes"]
            vals = [m[k]["median_ms"] for k in ("spoor_daemon", "spoor_disk", "spoor_scan", "rg") if m.get(k, {}).get("median_ms") is not None]
            best = min(vals) if vals else None
            def fmt(k):
                v = m.get(k, {}).get("median_ms")
                if v is None:
                    return "n/i"
                return f"**{v:.2f}**" if v == best else f"{v:.2f}"
            sf = m["spoor_daemon"].get("lines", 0)
            rf = m.get("rg", {}).get("lines")
            fcol = f"{sf} / {rf}" if rf is not None else str(sf)
            lines.append(
                f"| `{cname}` | `{q['id']}` | {fmt('spoor_daemon')} | "
                f"{fmt('spoor_disk')} | {fmt('spoor_scan')} | {fmt('rg')} | {fcol} |"
            )
    lines.append("")
    lines.append("| Corpus | `spoor files` (RAM) | `find` | `fd` | `bfd` |")
    lines.append("|---|---:|---:|---:|---:|")
    for cname, ff in a1["find_files"].items():
        fvals = [ff[k]["median_ms"] for k in ("spoor_files_ram", "find", "fd", "bfd") if ff.get(k, {}).get("median_ms") is not None]
        fbest = min(fvals) if fvals else None
        def ffmt(k, missing="not installed"):
            v = ff.get(k, {}).get("median_ms")
            if v is None:
                return missing
            return f"**{v:.2f} ms**" if v == fbest else f"{v:.2f} ms"
        lines.append(f"| `{cname}` | {ffmt('spoor_files_ram', 'n/a')} | {ffmt('find', 'n/a')} | {ffmt('fd')} | {ffmt('bfd')} |")
    lines.append("")
    lines.append(f"**JSON `v2` vs `v1` vs `rg -n` (`{a1['json_tokens']['corpus']}`, default 2,000-tok `spoor` budget vs unbounded `rg -n`):**")
    lines.append("")
    lines.append("| Query | `v2` (B / tok) | `v1` (B / tok) | Delta `v2` vs `v1` | `rg -n` (B / tok) |")
    lines.append("|---|---:|---:|---:|---:|")
    for row in a1["json_tokens"]["rows"]:
        rg_s = f"{row['rg_bytes']:,} / {row['rg_tokens']:,}" if "rg_bytes" in row else "n/i"
        lines.append(f"| `{row['id']}` | {row['v2_bytes']:,} / {row['v2_tokens']:,} | {row['v1_bytes']:,} / {row['v1_tokens']:,} | {row.get('v2_vs_v1_pct', 0):+.1f}% | {rg_s} |")
    lines.append("")

    a2 = report["axis2"]
    lines.append("### Axis 2 — Code Graph, Indexing & Live Consistency (`large7k`, 0 LLM tokens)")
    lines.append("")
    ib = a2["index_bytes"]
    rss = a2.get("daemon_rss") or {}
    lines.append(f"- **Cold single-pass build:** **{a2['cold_build_ms']:.1f} ms** (limit ≤ 2,000 ms: {'PASS' if a2['guardrails']['cold_build_le_2000ms'] else 'FAIL'})")
    lines.append(f"- **Disk footprint:** `base.bgi` {ib['base_bgi']:,} B + `graph.bgi` {ib['graph_bgi']:,} B = **{ib['total_bytes']:,} B ({ib['total_mb']:.2f} MiB)** (limit ≤ 25 MiB: {'PASS' if a2['guardrails']['size_le_25mb'] else 'FAIL'})")
    lines.append(f"- **User-cache isolation (no `<repo>/.spoor/`):** {'PASS' if a2['zero_git_pollution'] else 'FAIL'}")
    lines.append(f"- **Parallel `spoor status`:** {a2['status_median_ms']:.2f} ms")
    if rss:
        lines.append(f"- **Daemon RSS:** `VmRSS` {rss.get('vm_rss_kb')} kB / `RssAnon` {rss.get('rss_anon_kb')} kB")
    lines.append(f"- **PipesHub 7-mutation incremental consistency:** **{a2['mutations_7']['score']}**")
    lines.append("")
    lines.append("| Warm MCP Graph Query | Median (ms) | Min–Max (ms) | Bytes / Tokens | `<5 ms` |")
    lines.append("|---|---:|---:|---:|---|")
    for qname, qv in a2["warm_mcp_queries"].items():
        if qv.get("ok"):
            lines.append(f"| `{qname}` | **{qv['median_ms']:.2f}** | {qv['min_ms']:.2f}–{qv['max_ms']:.2f} | {qv['bytes']:,} B / {qv['tokens']:,} t | {'PASS' if qv['median_ms'] < 5.0 else 'OVER'} |")
        else:
            lines.append(f"| `{qname}` | FAIL | — | — | {qv.get('error', 'error')} |")
    lines.append("")

    a3 = report["axis3"]
    lines.append("### Axis 3 — Structured Edits & Deletion Safety")
    lines.append("")
    if a3.get("status") != "measured":
        lines.append(f"_Pending / skipped: {a3.get('reason', 'not run')}_")
    else:
        lines.append("| Operation | OK | Latency (ms) | Tokens | Notes |")
        lines.append("|---|---|---:|---:|---|")
        for k in ("rename_dry_run", "rename_apply", "edit_symbol", "atomic_rollback", "deletion_dangling_detection"):
            v = a3[k]
            note = ""
            if "whole_file_rewrite_tokens" in v:
                note = f"vs {v['whole_file_rewrite_tokens']} t whole-file"
            elif k == "rename_dry_run":
                note = f"unchanged={v['unchanged_on_disk']}"
            elif k == "atomic_rollback":
                note = f"refused={v['refused_stale_hash']}, preserved={v['bytes_preserved']}"
            lines.append(f"| `{k}` | {'PASS' if v['ok'] else 'FAIL'} | {v['ms']:.2f} | {v.get('tokens', '—')} | {note} |")
    lines.append("")

    a4 = report["axis4"]
    lines.append("### Axis 4 — 15-Task MCP Deterministic Eval (incl. `tools/list` schema overhead)")
    lines.append("")
    lines.append(f"- **Tools exposed:** **{a4['tool_count']}** (`{a4['schema_bytes']:,} B` / **{a4['schema_tokens']:,} tok** schema overhead)")
    lines.append(f"- **Result:** **{a4['passed']}/15 passed** ({a4['failed']} failed, {a4['skipped']} skipped), **{a4['calls']} calls**, `{a4['output_tokens']:,}` output tok + `{a4['schema_tokens']:,}` schema tok = **`{a4['total_tokens_with_schema']:,}` total tok**, `{a4['total_ms']:.1f} ms`")
    lines.append("")
    lines.append("| # | Task | Status | Tokens | ms |")
    lines.append("|---:|---|---|---:|---:|")
    for t in a4["tasks"]:
        lines.append(f"| {t['id']} | {t['desc']} | {t['status'].upper()} | {t['tokens']:,} | {t['ms']:.2f} |")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Deterministic 4-axis benchmark suite for spoor v0.3.0 (0 LLM tokens)")
    ap.add_argument("spoor", help="Path to spoor binary")
    ap.add_argument("--skip-edits", action="store_true", help="Skip Axis 3 edits and Axis 4 edit_code tasks")
    ap.add_argument("--post-consolidate", action="store_true", help="Assert exactly 7 MCP tools and account consolidated schema tokens")
    ap.add_argument("--json", dest="json_out", default=None, help="Write structured JSON report to path")
    ap.add_argument("--markdown", dest="md_out", default=None, help="Write Markdown table snippet to path")
    ap.add_argument("--runs", type=int, default=7, help="Measured runs per query (default: 7)")
    ap.add_argument("--small-n", type=int, default=500, help="Small polyglot corpus file count (default: 500)")
    ap.add_argument("--large-n", type=int, default=7000, help="Large polyglot corpus file count (default: 7000)")
    args = ap.parse_args()

    spoor = os.path.abspath(args.spoor)
    if not os.path.exists(spoor):
        sys.exit(f"spoor binary not found: {spoor}")

    tmp = tempfile.mkdtemp(prefix="spoor_bench_v03_")
    rt = os.path.join(tmp, "rt")
    ca = os.path.join(tmp, "ca")
    os.makedirs(rt, exist_ok=True)
    os.makedirs(ca, exist_ok=True)
    env = {
        **os.environ,
        "SPOOR_RUNTIME_DIR": rt,
        "SPOOR_CACHE_DIR": ca,
        "XDG_RUNTIME_DIR": rt,
        "XDG_CACHE_HOME": ca,
    }

    cleaned = False

    def cleanup():
        nonlocal cleaned
        if cleaned:
            return
        cleaned = True
        try:
            subprocess.run([spoor, "daemon", "stop"], env=env, capture_output=True, timeout=10)
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)

    atexit.register(cleanup)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda _s, _f: (cleanup(), sys.exit(130)))

    try:
        env_info = detect_environment(spoor)
        print(f"Benchmarking {env_info['spoor_version']} on {env_info['os']} ({env_info['cpu_model']}, {env_info['cpu_count']} vCPUs)", flush=True)
        small_dir = os.path.join(tmp, f"small{args.small_n}")
        large_dir = os.path.join(tmp, f"large{args.large_n}")
        t_gen = time.perf_counter()
        make_polyglot_corpus(small_dir, args.small_n)
        make_polyglot_corpus(large_dir, args.large_n)
        print(f"Generated corpora ({args.small_n} + {args.large_n} polyglot files) in {time.perf_counter() - t_gen:.2f}s", flush=True)

        axis1 = run_axis1(spoor, env, {"small500": small_dir, "large7k": large_dir}, env_info["rivals"], args.runs)
        # Stop Axis 1 daemon before Axis 2 clean cold-build isolation.
        timed([spoor, "daemon", "stop"], env=env)
        axis2 = run_axis2(spoor, tmp, env, large_dir, args.runs)
        axis3 = run_axis3(spoor, tmp, env, args.skip_edits)
        axis4 = run_axis4(spoor, tmp, env, args.skip_edits, args.post_consolidate)

        report = {
            "schema": "spoor.bench_v03/v1",
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "llm_tokens": 0,
            "corpora": {"small_n": args.small_n, "large_n": args.large_n},
            "runs": args.runs,
            "skip_edits": args.skip_edits,
            "post_consolidate": args.post_consolidate,
            "environment": env_info,
            "axis1": axis1,
            "axis2": axis2,
            "axis3": axis3,
            "axis4": axis4,
        }
        md = render_markdown(report)
        if args.json_out:
            with open(args.json_out, "w") as fh:
                json.dump(report, fh, indent=2)
            print(f"\nWrote JSON report: {args.json_out}", flush=True)
        if args.md_out:
            with open(args.md_out, "w") as fh:
                fh.write(md)
            print(f"Wrote Markdown snippet: {args.md_out}", flush=True)
        print("\n" + md, flush=True)
    finally:
        cleanup()


if __name__ == "__main__":
    main()
