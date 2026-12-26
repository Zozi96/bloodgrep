#!/usr/bin/env python3
"""Comprehensive v0.2.0 §6 agent benchmark and guardrail verification suite.

Measures all four axes on real Django and the synthetic 51k-file Rust corpus:
  1. Recall@budget (500, 1000, 2000 tokens): ranked vs walk on Django (Python,
     seeds 1/2/3 via bench/recall.py) and synth51k (Rust overlay with 30 defs
     in src/pkg199/ called across 40 early packages).
  2. Tokens per agent task (10 fixed tasks): raw scanner (rg and unlimited walk)
     vs spoor agent tools (ranked search, def, callers, explore, C3
     near-miss, C5 --also batch, C2 MCP session repeat, C4 rollup survey).
  3. Final N1->N4 MCP 6-task eval on Django (via bench/agent_eval.py --spoor-only).
  4. Guardrails, --spoor against --baseline: index size, cold/noop build,
     search -l Q1-Q5 latency, 3-way parity, idle daemon RSS, live edit freshness,
     and C6 hook size/latency.

Usage:
  python3 bench/bench_v020.py --spoor ./spoor --baseline /path/to/older/spoor \
      --django /path/to/django --synth /path/to/synth51k [--json OUT]
"""
import argparse
import atexit
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "bench"))
from agent_eval import Mcp, grep_files, index_size, isolated_env


def toks(nbytes):
    return (nbytes + 3) // 4


def version_of(binp):
    return "v" + timed([binp, "--version"])[1].split()[-1].lstrip("v")


def drop_local_index(root):
    """Remove `<root>/.spoor/`: v0.3.0 on prefers it to the user cache, so one
    left by the baseline would be measured as its own."""
    shutil.rmtree(os.path.join(root, ".spoor"), ignore_errors=True)


def timed(argv, env=None, stdin_text=None, cwd=None):
    t0 = time.perf_counter()
    p = subprocess.run(argv, input=stdin_text, capture_output=True, text=True, env=env, cwd=cwd)
    return p.returncode, p.stdout, p.stderr, (time.perf_counter() - t0) * 1000.0


def index_for(binp, root, env):
    """Index `root` in `env`. A search never builds an index: without one it
    scans, and the numbers would be those of the scan."""
    rc, _, err, _ = timed([binp, "index", root], env=env)
    assert rc == 0 and index_size(root, env) > 0, f"{binp} left no index for {root} (rc {rc}): {err}"


def median_runs(argv, runs=7, env=None):
    timed(argv, env=env)  # warmup
    times, rc, out = [], 0, ""
    for _ in range(runs):
        rc, out, _, ms = timed(argv, env=env)
        times.append(ms)
    return {"rc": rc, "bytes": len(out.encode()), "median_ms": round(statistics.median(times), 2),
            "min_ms": round(min(times), 2), "max_ms": round(max(times), 2), "out": out}


def bench_recall_django(spoor, django, seeds=(1, 2, 3), count=60):
    print("\n=== Axis 1a: Recall@budget — Django (Python) ===", flush=True)
    results = {}
    for seed in seeds:
        rc, out, err, ms = timed(["python3", os.path.join(REPO, "bench", "recall.py"), django, spoor, str(count), str(seed)])
        assert rc == 0, err + out
        results[f"seed_{seed}"] = out.strip().splitlines()
        print(f"[seed {seed}, {ms/1000:.1f}s]\n{out.strip()}", flush=True)
    return results


def bench_recall_synth_rust(spoor, synth_src):
    print("\n=== Axis 1b: Recall@budget — synth51k (Rust overlay) ===", flush=True)
    overlay = synth_src + "-recall"
    if os.path.exists(overlay):
        shutil.rmtree(overlay)
    shutil.copytree(synth_src, overlay, ignore=shutil.ignore_patterns(".spoor", ".tgrep"))
    try:
        names = [f"synth_recall_fn_{i:02d}" for i in range(30)]
        defs_path = os.path.join(overlay, "src", "pkg199", "bench_defs.rs")
        os.makedirs(os.path.dirname(defs_path), exist_ok=True)
        with open(defs_path, "w") as fh:
            for i, nm in enumerate(names):
                fh.write(f"pub fn {nm}(x: u64) -> u64 {{ x + {i + 1} }}\n")
        # Call every symbol in 40 early files (pkg000..pkg039) so walk order hits calls first.
        for pkg in range(40):
            d = os.path.join(overlay, "src", f"pkg{pkg:03d}")
            first = sorted(f for f in os.listdir(d) if f.endswith(".rs"))[0]
            with open(os.path.join(d, first), "a") as fh:
                fh.write("\nfn bench_calls() -> u64 {\n")
                for nm in names:
                    fh.write(f"    let _ = {nm}(1);\n")
                fh.write("    0\n}\n")
        tdir = os.path.join(overlay, "tests")
        os.makedirs(tdir, exist_ok=True)
        with open(os.path.join(tdir, "bench_calls.rs"), "w") as fh:
            for nm in names:
                fh.write(f"fn test_{nm}() {{ let _ = {nm}(2); }}\n")
        timed([spoor, "index", overlay, "--no-daemon"])
        res = {}
        for budget in (500, 1000, 2000):
            row = {}
            for order in ("ranked", "walk"):
                hits = 0
                for nm in names:
                    rc, out, _, _ = timed([spoor, "search", nm, overlay, "-w", "--json", "--order", order, "--no-daemon", "--budget", str(budget)])
                    data = json.loads(out)
                    if any(f["path"] == defs_path and any(f"pub fn {nm}" in m["text"] for m in f["matches"]) for f in data["files"]):
                        hits += 1
                row[order] = {"hits": hits, "total": len(names), "pct": round(100.0 * hits / len(names), 1)}
            res[str(budget)] = row
            print(f"budget {budget}: ranked {row['ranked']['hits']}/{len(names)} ({row['ranked']['pct']}%), walk {row['walk']['hits']}/{len(names)} ({row['walk']['pct']}%)", flush=True)
        return res
    finally:
        shutil.rmtree(overlay, ignore_errors=True)


def bench_tasks(spoor, django, synth, env):
    print("\n=== Axis 2: Tokens per agent task (10 tasks) ===", flush=True)
    have_rg = shutil.which("rg") is not None
    # rg arms are (label, argv, cwd) triples built by rg_arm(): ripgrep
    # repeats the search path on every output line, so the path it is given
    # is part of the measured output. An absolute path pads the byte/token
    # counts with the measuring machine's directory prefix, and "." would
    # prefix every line with "./" — either way the numbers could not be
    # reproduced anywhere else.
    gt_qs = grep_files(django, "QuerySet")

    def rg_arm(query, root):
        # Run rg from inside the corpus over its top-level entries, so the
        # paths printed are the plain relative ones (django/..., tests/...).
        entries = sorted(e for e in os.listdir(root) if not e.startswith("."))
        return (["rg", "-n", query] + entries, root)

    def measure(label, argv, check_fn, calls=1, cwd=None):
        rc, out, err, ms = timed(argv, env=env, cwd=cwd)
        nb = len(out.encode())
        ok = bool(check_fn(out))
        return {"label": label, "rc": rc, "calls": calls, "bytes": nb, "tokens": toks(nb), "ms": round(ms, 1), "pass": ok}

    def measure_multi(label, argvs, check_fn, cwd=None):
        buf, total_b, total_ms = [], 0, 0.0
        for a in argvs:
            rc, out, _, ms = timed(a, env=env, cwd=cwd)
            buf.append(out)
            total_b += len(out.encode())
            total_ms += ms
        joined = "\n".join(buf)
        return {"label": label, "calls": len(argvs), "bytes": total_b, "tokens": toks(total_b), "ms": round(total_ms, 1), "pass": bool(check_fn(joined))}

    def chk_qs_def(t):
        return "db/models/query.py" in t and "class QuerySet" in t

    def chk_wsgi(t):
        return "core/wsgi.py" in t and "def get_wsgi_application" in t

    def chk_pdt(t):
        return "utils/dateparse.py" in t and "def parse_datetime" in t

    def chk_explore_qs(t):
        return chk_qs_def(t) and sum(f in t for f in gt_qs) >= 3

    def chk_callers_gr(t):
        return "core/handlers/wsgi.py" in t and "core/handlers/exception.py" in t

    def chk_batch(t):
        return chk_qs_def(t) and chk_wsgi(t) and chk_pdt(t)

    # Warm daemon on both corpora.
    timed([spoor, "search", "-l", "class QuerySet", django], env=env)
    timed([spoor, "search", "-l", "ZQX_NEEDLE_SYMBOL", synth], env=env)

    # MCP session repeat (Task 9).
    S = Mcp([spoor, "mcp"], cwd=django, env=env)
    t1_txt, t1_b, t1_ms = S.tool("search_code", {"pattern": "QuerySet", "path": django, "json": True})
    S.tool("search_code", {"pattern": "ZZZZ_FLUSH_REMEMBER", "path": django, "json": True})
    t2_txt, t2_b, t2_ms = S.tool("search_code", {"pattern": "QuerySet", "path": django, "json": True})
    S.close()
    t2_ok = "in_context" in t2_txt and json.loads(t2_txt).get("session", {}).get("in_context_matches", 0) > 0

    tasks = [
        ("1. Django def QuerySet",
         [("rg", *rg_arm("QuerySet", django)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "QuerySet", django, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-ranked", [spoor, "search", "QuerySet", django, "--json"]),
          ("spoor-def", [spoor, "def", "QuerySet", django])],
         chk_qs_def),
        ("2. Django def get_wsgi_application",
         [("rg", *rg_arm("get_wsgi_application", django)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "get_wsgi_application", django, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-def", [spoor, "def", "get_wsgi_application", django])],
         chk_wsgi),
        ("3. Django def parse_datetime",
         [("rg", *rg_arm("parse_datetime", django)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "parse_datetime", django, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-ranked", [spoor, "search", "parse_datetime", django, "--json"]),
          ("spoor-def", [spoor, "def", "parse_datetime", django])],
         chk_pdt),
        ("4. Django explore QuerySet",
         [("rg", *rg_arm("QuerySet", django)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "QuerySet", django, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-explore", [spoor, "explore", "QuerySet", django])],
         chk_explore_qs),
        ("5. Django callers get_response",
         [("rg", *rg_arm("get_response", django)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "get_response", django, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-callers", [spoor, "callers", "get_response", django])],
         chk_callers_gr),
        ("6. Django near-miss getResponce",
         [("rg", *rg_arm("getResponce", django)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "getResponce", django, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-json", [spoor, "search", "getResponce", django, "--json"])],
         lambda t: "get_response" in t),
        ("7. Django text SILENCED_SYSTEM_CHECKS",
         [("rg", *rg_arm("SILENCED_SYSTEM_CHECKS", django)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "SILENCED_SYSTEM_CHECKS", django, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-ranked", [spoor, "search", "SILENCED_SYSTEM_CHECKS", django, "--json"])],
         lambda t: "conf/global_settings.py" in t),
        ("10. synth51k survey fn *_handler",
         [("rg", *rg_arm("fn [a-z_]+_handler", synth)) if have_rg else None,
          ("walk-unlim", [spoor, "search", "fn [a-z_]+_handler", synth, "--order", "walk", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]),
          ("spoor-ranked", [spoor, "search", "fn [a-z_]+_handler", synth, "--json"])],
         lambda t: "special_handler" in t),
    ]

    out_rows = []
    for name, variants, chk in tasks:
        row = {"task": name, "arms": []}
        for v in variants:
            if v is None:
                continue
            r = measure(v[0], v[1], chk, cwd=v[2] if len(v) > 2 else None)
            row["arms"].append(r)
        out_rows.append(row)
        print(f"{name:38} " + " | ".join(f"{a['label']}={a['tokens']}t ({'P' if a['pass'] else 'F'}, {a['ms']}ms)" for a in row["arms"]), flush=True)

    # Task 8: 3-query batch.
    t8 = {"task": "8. Django 3-query batch", "arms": []}
    if have_rg:
        t8["arms"].append(measure_multi("rg-x3", [
            rg_arm("QuerySet", django)[0],
            rg_arm("get_wsgi_application", django)[0],
            rg_arm("parse_datetime", django)[0],
        ], chk_batch, cwd=django))
    t8["arms"].append(measure("spoor-also", [
        spoor, "search", "QuerySet", django, "--also", "get_wsgi_application", "--also", "parse_datetime", "--json"
    ], chk_batch))
    out_rows.append(t8)
    print(f"{t8['task']:38} " + " | ".join(f"{a['label']}={a['tokens']}t/{a['calls']}c ({'P' if a['pass'] else 'F'}, {a['ms']}ms)" for a in t8["arms"]), flush=True)

    # Task 9: Session repeat.
    t9 = {"task": "9. Django session repeat (QuerySet)", "arms": []}
    if have_rg:
        t9["arms"].append(measure("rg", rg_arm("QuerySet", django)[0], chk_qs_def, cwd=django))
    t9["arms"].append({"label": "mcp-turn1", "calls": 1, "bytes": t1_b, "tokens": toks(t1_b), "ms": round(t1_ms, 1), "pass": chk_qs_def(t1_txt)})
    t9["arms"].append({"label": "mcp-turn2-refs", "calls": 1, "bytes": t2_b, "tokens": toks(t2_b), "ms": round(t2_ms, 1), "pass": t2_ok})
    out_rows.append(t9)
    print(f"{t9['task']:38} " + " | ".join(f"{a['label']}={a['tokens']}t ({'P' if a['pass'] else 'F'}, {a['ms']}ms)" for a in t9["arms"]), flush=True)
    return out_rows


def bench_guardrails(spoor, baseline, django, synth):
    base_v, new_v = version_of(baseline), version_of(spoor)
    if base_v == new_v:
        base_v += "-baseline"
    print(f"\n=== Axis 4: Guardrails ({new_v} vs {base_v}) ===", flush=True)
    out = {"index": {}, "latency": {}, "parity": {}, "rss": {}, "freshness": {}, "hooks": {}}

    # Index cold/noop/size comparison.
    for label, binp in [(base_v, baseline), (new_v, spoor)]:
        rt = tempfile.mkdtemp(prefix=f"spoor-idx-{label}-")
        try:
            out["index"][label] = {}
            for cname, path in [("django", django), ("synth51k", synth)]:
                drop_local_index(path)
                env = isolated_env(os.path.join(rt, cname))
                rc, _, _, cold_ms = timed([binp, "index", path, "--no-daemon"], env=env)
                sz = index_size(path, env)
                assert rc == 0 and sz > 0, f"{label} left no index for {cname} (rc {rc})"
                noop_ms = statistics.median([timed([binp, "index", path, "--no-daemon"], env=env)[3] for _ in range(3)])
                out["index"][label][cname] = {"rc": rc, "cold_ms": round(cold_ms, 1), "noop_ms": round(noop_ms, 1), "bytes": sz}
                print(f"INDEX {label} {cname}: cold={cold_ms:.1f}ms noop={noop_ms:.1f}ms size={sz:,}B", flush=True)
        finally:
            shutil.rmtree(rt, ignore_errors=True)

    # Idle daemon RSS.
    for label, binp in [(base_v, baseline), (new_v, spoor)]:
        rt = tempfile.mkdtemp(prefix=f"spoor-rss-{label}-")
        env = isolated_env(rt)
        try:
            timed([binp, "daemon", "start"], env=env)
            time.sleep(0.2)
            _, st, _, _ = timed([binp, "daemon", "status"], env=env)
            pid = st.split("pid ")[1].split(",")[0].strip()
            vals = {}
            for line in open(f"/proc/{pid}/status").read().splitlines():
                for k in ("VmRSS", "RssAnon", "RssFile", "VmExe", "Threads"):
                    if line.startswith(k + ":"):
                        vals[k] = line.split(":", 1)[1].strip()
            out["rss"][label] = vals
            print(f"RSS {label} (bin={os.path.getsize(binp):,}B): {vals}", flush=True)
        finally:
            timed([binp, "daemon", "stop"], env=env)
            shutil.rmtree(rt, ignore_errors=True)

    # Latency -l Q1-Q5.
    qspecs = [
        ("django", django, [
            ("Q1 class QuerySet", "class QuerySet", []),
            ("Q2 def [a-z_]+_handler", "def [a-z_]+_handler", []),
            ("Q3 from django", "from django", []),
            ("Q4 [0-9]{4}", "[0-9]{4}", []),
            ("Q5 -F def get", "def get", ["-F"]),
        ]),
        ("synth51k", synth, [
            ("Q1 ZQX_NEEDLE_SYMBOL", "ZQX_NEEDLE_SYMBOL", []),
            ("Q2 fn [a-z_]+_handler", "fn [a-z_]+_handler", []),
            ("Q3 compute_total", "compute_total", []),
            ("Q4 [0-9]{4}", "[0-9]{4}", []),
            ("Q5 -F // def fake(", "// def fake(", ["-F"]),
        ]),
    ]
    # Latency -l Q1-Q5: interleaved alternating A/B runs to eliminate CPU drift.
    rt1 = tempfile.mkdtemp(prefix="spoor-lat-base-")
    rt2 = tempfile.mkdtemp(prefix="spoor-lat-next-")
    e1 = isolated_env(rt1)
    e2 = isolated_env(rt2)
    try:
        # Each binary works on its own copy: a `.spoor/` left by the baseline would
        # be preferred to the new binary's index, and be in an older format. The
        # copies' paths are equally long, since an answer repeats them per file.
        assert len(rt1) == len(rt2)
        roots1, roots2 = {}, {}
        for cname, root, _ in qspecs:
            for rt, roots in ((rt1, roots1), (rt2, roots2)):
                roots[cname] = shutil.copytree(root, os.path.join(rt, cname), symlinks=True,
                                               ignore=shutil.ignore_patterns(".spoor"))
        for binp, e, roots in [(baseline, e1, roots1), (spoor, e2, roots2)]:
            timed([binp, "daemon", "start"], env=e)
            for root in roots.values():
                index_for(binp, root, e)
                timed([binp, "search", "[0-9]{4}", root, "-l", "--budget", "0", "--max-files", "0", "--max-per-file", "0"], env=e)
        out["latency"][base_v] = {}
        out["latency"][new_v] = {}
        for cname, root, queries in qspecs:
            for qname, pat, extra in queries:
                c1 = [baseline, "search", *extra, pat, roots1[cname], "-l", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]
                c2 = [spoor, "search", *extra, pat, roots2[cname], "-l", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]
                _, o1, _, _ = timed(c1, env=e1)
                _, o2, _, _ = timed(c2, env=e2)
                f1, f2 = len(o1.splitlines()), len(o2.splitlines())
                t1, t2 = [], []
                for i in range(21):
                    order = [(base_v, c1, e1, t1), (new_v, c2, e2, t2)] if i % 2 == 0 else [(new_v, c2, e2, t2), (base_v, c1, e1, t1)]
                    for _, cmd, e, arr in order:
                        _, _, _, ms = timed(cmd, env=e)
                        arr.append(ms)
                key = f"{cname} {qname}"
                out["latency"][base_v][key] = {"median_ms": round(statistics.median(t1), 2), "min_ms": round(min(t1), 2), "max_ms": round(max(t1), 2), "files": f1}
                out["latency"][new_v][key] = {"median_ms": round(statistics.median(t2), 2), "min_ms": round(min(t2), 2), "max_ms": round(max(t2), 2), "files": f2}
    finally:
        for binp, e, rt in [(baseline, e1, rt1), (spoor, e2, rt2)]:
            timed([binp, "daemon", "stop"], env=e)
            shutil.rmtree(rt, ignore_errors=True)

    print(f"{'Corpus / Query':34} {base_v + ' ms':>10} {new_v + ' ms':>10} {'delta':>9} {'files':>11}")
    for k in out["latency"][base_v]:
        a = out["latency"][base_v][k]
        b = out["latency"][new_v][k]
        pct = (b["median_ms"] - a["median_ms"]) / a["median_ms"] * 100.0 if a["median_ms"] > 0 else 0.0
        print(f"{k:34} {a['median_ms']:10.2f} {b['median_ms']:10.2f} {pct:+8.1f}% {a['files']:5d}/{b['files']:<5d}", flush=True)

    # 3-way parity on the new binary + live edit freshness + C6 hook checks.
    rt = tempfile.mkdtemp(prefix="spoor-par-")
    env = isolated_env(rt)
    try:
        timed([spoor, "daemon", "start"], env=env)
        for _, root, _ in qspecs:
            index_for(spoor, root, env)
        for cname, root, queries in qspecs:
            for qname, pat, extra in queries:
                res = {}
                for mode, mflags in [("daemon", []), ("disk", ["--no-daemon"]), ("scan", ["--scan"])]:
                    rc, txt, _, _ = timed([spoor, "search", *extra, pat, root, "--files-only", "--json", "--budget", "0", "--max-files", "0", "--max-per-file", "0", *mflags], env=env)
                    d = json.loads(txt)
                    res[mode] = (d["examined_files"], d["total_files"], d["total_matches"])
                ok = res["daemon"] == res["disk"] == res["scan"]
                out["parity"][f"{cname} {qname}"] = {"ok": ok, "modes": res}
                if not ok:
                    print(f"PARITY FAIL {cname} {qname}: {res}", flush=True)
        print(f"PARITY: {sum(v['ok'] for v in out['parity'].values())}/{len(out['parity'])} identical (daemon == disk == scan)", flush=True)

        # Live edit freshness under daemon.
        timed([spoor, "search", "-l", "class QuerySet", django], env=env)
        probe_tok = "SPOOR_LIVE_FRESHNESS_PROBE"
        probe_file = os.path.join(django, "_spoor_live_probe.py")
        try:
            with open(probe_file, "w") as fh:
                fh.write(f"def probe():\n    return '{probe_tok}'\n")
            rc1, out1, _, ms1 = timed([spoor, "search", "-l", probe_tok, django], env=env)
            found = rc1 == 0 and "_spoor_live_probe.py" in out1
        finally:
            if os.path.exists(probe_file):
                os.unlink(probe_file)
        rc2, out2, _, ms2 = timed([spoor, "search", "-l", probe_tok, django], env=env)
        gone = rc2 == 1 and out2.strip() == ""
        out["freshness"] = {"found": found, "add_ms": round(ms1, 1), "gone": gone, "del_ms": round(ms2, 1)}
        print(f"FRESHNESS: found={found} ({ms1:.1f}ms), gone={gone} ({ms2:.1f}ms)", flush=True)

        # C6 hook measurements on Django.
        rc_s, sout, _, sms = timed([spoor, "hook", "session-start", "--agent", "claude"], env=env,
                                   stdin_text=json.dumps({"cwd": django}))
        sctx = json.loads(sout)["hookSpecificOutput"]["additionalContext"]
        rc_h, hout, _, hms = timed([spoor, "hook", "pre-tool", "--agent", "claude"], env=env,
                                   stdin_text=json.dumps({
                                       "tool_name": "Edit",
                                       "tool_input": {
                                           "file_path": os.path.join(django, "django/db/models/query.py"),
                                           "old_string": "class QuerySet(AltersData):",
                                           "new_string": "class QuerySet(AltersData, Base):",
                                       },
                                       "cwd": django,
                                   }))
        hobj = json.loads(hout) if hout.strip() else {}
        hctx = hobj.get("hookSpecificOutput", {}).get("additionalContext", "")
        rc_q, qout, _, qms = timed([spoor, "hook", "pre-tool", "--agent", "claude"], env=env,
                                   stdin_text=json.dumps({
                                       "tool_name": "Edit",
                                       "tool_input": {
                                           "file_path": os.path.join(django, "django/db/models/query.py"),
                                           "old_string": "class QuerySet(AltersData):\n    pass",
                                           "new_string": "class QuerySet(AltersData):\n    return 1",
                                       },
                                       "cwd": django,
                                   }))
        out["hooks"] = {
            "session_start_bytes": len(sctx.encode()),
            "session_start_tokens": toks(len(sctx.encode())),
            "session_start_ms": round(sms, 1),
            "session_start_text": sctx,
            "pre_edit_warn_bytes": len(hctx.encode()),
            "pre_edit_warn_ms": round(hms, 1),
            "pre_edit_warn_decision": hobj.get("hookSpecificOutput", {}).get("permissionDecision"),
            "pre_edit_warn_text": hctx,
            "pre_edit_silent_bytes": len(qout.strip().encode()),
            "pre_edit_silent_ms": round(qms, 1),
        }
        print(f"HOOKS: session-start {out['hooks']['session_start_bytes']}B ({out['hooks']['session_start_tokens']}t) {sms:.1f}ms; pre-edit warn {out['hooks']['pre_edit_warn_bytes']}B ({out['hooks']['pre_edit_warn_decision']}) {hms:.1f}ms; silent {qms:.1f}ms", flush=True)
    finally:
        timed([spoor, "daemon", "stop"], env=env)
        shutil.rmtree(rt, ignore_errors=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spoor", default="./spoor")
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--django", required=True)
    ap.add_argument("--synth", required=True)
    ap.add_argument("--json", default=None)
    args = ap.parse_args()

    spoor = os.path.abspath(args.spoor)
    baseline = os.path.abspath(args.baseline)
    django = os.path.abspath(args.django)
    synth = os.path.abspath(args.synth)

    # Everything below indexes into this cache, never into the user's own.
    cache = tempfile.mkdtemp(prefix="spoor-bench-cache-")
    atexit.register(shutil.rmtree, cache, ignore_errors=True)
    os.environ["SPOOR_CACHE_DIR"] = cache

    report = {}
    report["recall_django"] = bench_recall_django(spoor, django)
    report["recall_synth_rust"] = bench_recall_synth_rust(spoor, synth)

    rt = tempfile.mkdtemp(prefix="spoor-tasks-")
    env = {**os.environ, "SPOOR_RUNTIME_DIR": rt}
    try:
        timed([spoor, "index", django], env=env)
        timed([spoor, "index", synth], env=env)
        report["tasks"] = bench_tasks(spoor, django, synth, env)
    finally:
        timed([spoor, "daemon", "stop"], env=env)
        shutil.rmtree(rt, ignore_errors=True)

    print("\n=== Axis 3: Final N1->N4 MCP 6-task eval (Django) ===", flush=True)
    ae_work = tempfile.mkdtemp(prefix="agent-eval-final-")
    ae_json = ae_work + ".json"
    try:
        rc, out, err, _ = timed(["python3", os.path.join(REPO, "bench", "agent_eval.py"),
                                 "--corpus", django, "--spoor", spoor, "--spoor-only",
                                 "--workdir", ae_work, "--json", ae_json])
        assert rc == 0, err + out
        print(out.strip(), flush=True)
        report["agent_eval"] = json.load(open(ae_json))
    finally:
        shutil.rmtree(ae_work, ignore_errors=True)
        if os.path.exists(ae_json):
            os.unlink(ae_json)

    report["guardrails"] = bench_guardrails(spoor, baseline, django, synth)

    if args.json:
        with open(args.json, "w") as fh:
            json.dump(report, fh, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
