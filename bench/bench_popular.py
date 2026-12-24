#!/usr/bin/env python3
"""Benchmark: bloodgrep (indexado/scan) vs rg, grep -r, git grep,
ag, ugrep y tgrep (disco y servidor residente).

Uso: bench_popular.py [out_raw.json] [--bloodgrep BIN] [--tgrep BIN]
       [--synth DIR] [--django DIR] [--runs N]
Configuración también por entorno: BLOODGREP_BIN, TGREP_BIN,
BENCH_SYNTH_DIR, BENCH_DJANGO_DIR. Defaults: el ./bloodgrep de este
repo, tgrep del PATH, ~/bench-corpus-big y ~/bench-django.
Las herramientas que no estén instaladas se saltan y quedan
anotadas como "NOT AVAILABLE" en el JSON crudo.
Metodología: mediana de 7 corridas, 1 warmup previo, caché caliente,
modo -l (solo archivos) para velocidad pura; paridad = conjunto de
archivos + nº de líneas con match por herramienta; corrida extra con
salida completa (bloodgrep JSON vs rg texto) en aguja y regex media.
Los resultados medidos con esta metodología están en ../BENCHMARKS.md.
"""
import argparse, json, os, shutil, statistics, subprocess, sys, tempfile, time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_ap = argparse.ArgumentParser(description="Benchmark de bloodgrep vs herramientas populares")
_ap.add_argument("out", nargs="?", default="raw_results.json")
_ap.add_argument("--bloodgrep", default=os.environ.get("BLOODGREP_BIN", os.path.join(REPO, "bloodgrep")))
_ap.add_argument("--tgrep", default=os.environ.get("TGREP_BIN", shutil.which("tgrep") or "tgrep"))
_ap.add_argument("--synth", default=os.environ.get("BENCH_SYNTH_DIR", os.path.expanduser("~/bench-corpus-big")))
_ap.add_argument("--django", default=os.environ.get("BENCH_DJANGO_DIR", os.path.expanduser("~/bench-django")))
_ap.add_argument("--runs", type=int, default=7)
_args = _ap.parse_args()

BG = _args.bloodgrep
TG = _args.tgrep
N = _args.runs
OUT = _args.out
RT_DIR = tempfile.mkdtemp(prefix="bloodgrep-bench-rt-")
BG_ENV = dict(os.environ, BLOODGREP_RUNTIME_DIR=RT_DIR)

def _have(path):
    return os.path.exists(path) if os.sep in path else shutil.which(path) is not None

if not _have(BG):
    sys.exit(f"bloodgrep no encontrado: {BG} (compila con ./build.sh o pasa --bloodgrep/BLOODGREP_BIN)")
AVAIL = {"bloodgrep-daemon": True, "bloodgrep-disk": True, "bloodgrep-scan": True,
         "rg": _have("rg"), "grep-r": _have("grep"), "git-grep": _have("git"),
         "ag": _have("ag"), "ugrep": _have("ugrep"),
         "tgrep-disco": _have(TG), "tgrep-serve": _have(TG)}

CORPORA = {
    "sintetico-51k": {
        "path": _args.synth,
        "queries": [
            ("Q1-aguja", "ZQX_NEEDLE_SYMBOL", False),
            ("Q2-regex-media", "fn [a-z_]+_handler", False),
            ("Q3-ubicuo", "compute_total", False),
            ("Q4-sin-literal", "[0-9]{4}", False),
            ("Q5-fixed-mitad", "// def fake(", True),
        ],
    },
    "django-real": {
        "path": _args.django,
        "queries": [
            ("Q1-aguja", "class QuerySet", False),
            ("Q2-regex-media", "def [a-z_]+_handler", False),
            ("Q3-amplio", "from django", False),
            ("Q4-sin-literal", "[0-9]{4}", False),
            ("Q5-fixed-comun", "def get", True),
        ],
    },
}

def run(cmd, timeout=600, env=None):
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    return (time.perf_counter() - t0) * 1000, p

def median_ms(cmd, n=N, env=None):
    run(cmd, env=env)  # warmup
    return statistics.median([run(cmd, env=env)[0] for _ in range(n)])

def relset(stdout, root):
    out = set()
    for line in stdout.splitlines():
        line = line.strip()
        if not line or line.startswith("scope:"):
            continue
        line = line.split(" (")[0]  # bloodgrep --files-only: "path (N matches)"
        if os.path.isabs(line):
            line = os.path.relpath(line, root)
        line = line[2:] if line.startswith("./") else line
        out.add(line)
    return out

def count_lines(cmd, root):
    """Suma de conteos por archivo (formato path:count) -> (files_set, lineas)."""
    _, p = run(cmd)
    files, total = set(), 0
    for line in p.stdout.splitlines():
        if ":" not in line:
            continue
        path, _, num = line.rpartition(":")
        try:
            total += int(num)
        except ValueError:
            continue
        if os.path.isabs(path):
            path = os.path.relpath(path, root)
        files.add(path[2:] if path.startswith("./") else path)
    return files, total

def bg_index_size(root):
    total = 0
    for name in ("base.bgi", "delta.bgi"):
        p = os.path.join(root, ".bloodgrep", name)
        if os.path.exists(p):
            total += os.path.getsize(p)
    return total if total > 0 else None

results = {"corpora": {}, "tools_versions": {}}
for tool, cmd in [("bloodgrep", [BG, "--version"]),
                  ("rg", ["rg", "--version"]), ("grep", ["grep", "--version"]),
                  ("git", ["git", "--version"]), ("ag", ["ag", "--version"]),
                  ("ugrep", ["ugrep", "--version"]), ("tgrep", [TG, "--version"])]:
    try:
        _, p = run(cmd)
        results["tools_versions"][tool] = (p.stdout or p.stderr).splitlines()[0] if (p.stdout or p.stderr) else "?"
    except Exception as e:
        results["tools_versions"][tool] = f"ERROR {e}"

EXCL = ["--exclude-dir=.git", "--exclude-dir=.bloodgrep", "--exclude-dir=.tgrep", "--exclude-dir=gen_ignored"]

def tool_cmds(root, pat, fixed):
    cmds = {}
    bgf = ["-F"] if fixed else []
    cmds["bloodgrep-daemon"] = [BG, "search"] + bgf + [pat, root, "-l", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]
    cmds["bloodgrep-disk"] = [BG, "search"] + bgf + [pat, root, "-l", "--no-daemon", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]
    cmds["bloodgrep-scan"] = [BG, "search"] + bgf + [pat, root, "-l", "--scan", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]
    cmds["rg"] = ["rg", "-l", "--no-messages"] + (["-F"] if fixed else []) + [pat, root]
    cmds["grep-r"] = ["grep", "-r", "-l"] + (["-F"] if fixed else ["-E"]) + EXCL + ["--exclude=*.log", pat, root]
    cmds["git-grep"] = ["git", "-C", root, "grep", "-l"] + (["-F"] if fixed else ["-E"]) + ["--", pat]
    cmds["ag"] = ["ag", "-l"] + (["-F"] if fixed else []) + ["--", pat, root]
    cmds["ugrep"] = ["ugrep", "-r", "-l"] + (["-F"] if fixed else []) + EXCL + [pat, root]
    cmds["tgrep-disco"] = [TG, "-l"] + (["-F"] if fixed else []) + ["--", pat, root]
    return cmds

def count_cmds(root, pat, fixed):
    cmds = {}
    cmds["rg"] = ["rg", "-c", "--no-messages"] + (["-F"] if fixed else []) + [pat, root]
    cmds["grep-r"] = ["grep", "-r", "-c"] + (["-F"] if fixed else ["-E"]) + EXCL + ["--exclude=*.log", pat, root]
    cmds["git-grep"] = (["git", "-C", root, "grep", "-c", "-F", "--", pat] if fixed
                        else ["git", "-C", root, "grep", "-c", "-E", "--", pat])
    return cmds

try:
  for cname, corpus in CORPORA.items():
    root = corpus["path"]
    if not os.path.isdir(root):
        print(f"\n=== {cname}: {root} NO EXISTE — corpus saltado ===", flush=True)
        continue
    print(f"\n=== {cname}: {root} ===", flush=True)
    cdata = {"path": root, "index": {}, "queries": {}}
    nfiles = int(subprocess.run(["bash", "-c", f"find '{root}' -type f -not -path '*/.git/*' -not -path '*/.bloodgrep/*' -not -path '*/.tgrep/*' | wc -l"], capture_output=True, text=True).stdout.strip())
    size = subprocess.run(["du", "-sb", root], capture_output=True, text=True).stdout.split()[0]
    cdata["files"] = nfiles; cdata["bytes"] = int(size)
    print(f"archivos={nfiles} bytes={size}", flush=True)

    # --- índices: build frío ---
    run([BG, "daemon", "stop"], env=BG_ENV)
    run([BG, "drop", root], env=BG_ENV)
    ms, p = run([BG, "index", root, "--no-daemon"], env=BG_ENV); cdata["index"]["bloodgrep_build_ms"] = ms
    cdata["index"]["bloodgrep_size"] = bg_index_size(root)
    cdata["index"]["bloodgrep_incr_nochange_ms"] = median_ms([BG, "index", root, "--no-daemon"], 3, env=BG_ENV)
    print(f"bloodgrep index build {ms:.0f} ms incr={cdata['index']['bloodgrep_incr_nochange_ms']:.0f} ms size={cdata['index']['bloodgrep_size']}", flush=True)
    # Start global daemon and warm repo attach
    run([BG, "daemon", "start"], env=BG_ENV)
    run([BG, "search", "[0-9]{4}", root, "-l", "--budget", "0", "--max-files", "0"], env=BG_ENV)

    if AVAIL["tgrep-disco"]:
        shutil.rmtree(os.path.join(root, ".tgrep"), ignore_errors=True)
        ms, p = run([TG, "index", root]); cdata["index"]["tgrep_build_ms"] = ms
        cdata["index"]["tgrep_stdout_tail"] = (p.stdout + p.stderr).strip().splitlines()[-2:]
        sz = subprocess.run(["du", "-sb", os.path.join(root, ".tgrep")], capture_output=True, text=True).stdout
        cdata["index"]["tgrep_size"] = int(sz.split()[0]) if sz.split() else None
        ms2, _ = run([TG, "index", root]); cdata["index"]["tgrep_reindex_ms"] = ms2
        print(f"tgrep index build {ms:.0f} ms reindex {ms2:.0f} ms size={cdata['index']['tgrep_size']}", flush=True)
    else:
        cdata["index"]["tgrep_build_ms"] = "NOT AVAILABLE"
        print("tgrep no disponible — se salta", flush=True)

    # --- servidor tgrep ---
    server = None
    ready = False
    if AVAIL["tgrep-serve"]:
        server = subprocess.Popen([TG, "serve", root], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(120):
            time.sleep(1)
            _, st = run([TG, "status", root])
            if "complete" in (st.stdout + st.stderr).lower():
                ready = True; break
    cdata["index"]["tgrep_server_ready"] = ready
    print(f"tgrep serve ready={ready}", flush=True)

    try:
        for qlabel, pat, fixed in corpus["queries"]:
            q = {"pattern": pat, "fixed": fixed, "times_ms": {}, "files": {}, "line_counts": {}}
            cmds = tool_cmds(root, pat, fixed)
            # tgrep-serve usa el mismo comando cliente que tgrep-disco (autoconecta)
            order = ["bloodgrep-daemon", "bloodgrep-disk", "bloodgrep-scan", "rg", "grep-r", "git-grep", "ag", "ugrep", "tgrep-disco"]
            for tool in order:
                if not AVAIL[tool]:
                    q["times_ms"][tool] = "NOT AVAILABLE"
                    continue
                if tool == "tgrep-disco" and server is not None and server.poll() is None:
                    continue  # con servidor vivo, el cliente usaría el servidor; disco se mide tras apagarlo
                try:
                    env = BG_ENV if tool.startswith("bloodgrep") else None
                    q["times_ms"][tool] = median_ms(cmds[tool], env=env)
                    _, p = run(cmds[tool], env=env)
                    q["files"][tool] = sorted(relset(p.stdout, root))
                except Exception as e:
                    q["times_ms"][tool] = f"ERROR {e}"
                print(f"  {qlabel} {tool}: {q['times_ms'][tool] if isinstance(q['times_ms'][tool], str) else round(q['times_ms'][tool],1)} ms files={len(q['files'].get(tool, []))}", flush=True)
            # bloodgrep paridad JSON (matches/líneas)
            bgf = ["-F"] if fixed else []
            _, p = run([BG, "search"] + bgf + [pat, root, "--index", "--json", "--budget", "0", "--max-files", "0", "--max-per-file", "0"], env=BG_ENV)
            try:
                j = json.loads(p.stdout)
                q["files"]["bloodgrep-json"] = sorted(os.path.relpath(f["path"], root) for f in j["files"])
                q["line_counts"]["bloodgrep"] = j["total_matches"]
            except Exception as e:
                q["line_counts"]["bloodgrep"] = f"ERROR {e}"
            for tool, cc in count_cmds(root, pat, fixed).items():
                try:
                    fs, tot = count_lines(cc, root)
                    q["line_counts"][tool] = tot
                    q.setdefault("files_count_mode", {})[tool] = sorted(fs)
                except Exception as e:
                    q["line_counts"][tool] = f"ERROR {e}"
            # tgrep con servidor
            tcmd = [TG, "-l"] + (["-F"] if fixed else []) + ["--", pat, root]
            if server is None:
                q["times_ms"]["tgrep-serve"] = "NOT AVAILABLE"
                cdata["queries"][qlabel] = q
                results["corpora"][cname] = cdata
                with open(OUT, "w") as fh: json.dump(results, fh, indent=1)
                continue
            try:
                q["times_ms"]["tgrep-serve"] = median_ms(tcmd)
                _, p = run(tcmd)
                q["files"]["tgrep-serve"] = sorted(relset(p.stdout, root))
            except Exception as e:
                q["times_ms"]["tgrep-serve"] = f"ERROR {e}"
            print(f"  {qlabel} tgrep-serve: {q['times_ms'].get('tgrep-serve')} files={len(q['files'].get('tgrep-serve', []))}", flush=True)
            cdata["queries"][qlabel] = q
            results["corpora"][cname] = cdata
            with open(OUT, "w") as fh: json.dump(results, fh, indent=1)
    finally:
        if server is not None:
            server.terminate()
            try: server.wait(timeout=10)
            except Exception: server.kill()
    # tgrep-disco sin servidor
    for qlabel, pat, fixed in corpus["queries"]:
        q = cdata["queries"][qlabel]
        if not AVAIL["tgrep-disco"]:
            q["times_ms"]["tgrep-disco"] = "NOT AVAILABLE"
            continue
        tcmd = [TG, "-l"] + (["-F"] if fixed else []) + ["--", pat, root]
        try:
            q["times_ms"]["tgrep-disco"] = median_ms(tcmd)
            _, p = run(tcmd)
            q["files"]["tgrep-disco"] = sorted(relset(p.stdout, root))
        except Exception as e:
            q["times_ms"]["tgrep-disco"] = f"ERROR {e}"
        print(f"  {qlabel} tgrep-disco: {q['times_ms'].get('tgrep-disco')} files={len(q['files'].get('tgrep-disco', []))}", flush=True)
    # salida completa: bloodgrep JSON vs rg texto (Q1 y Q2)
    q = {}
    for qlabel, pat, fixed in corpus["queries"][:2]:
        bgf = ["-F"] if fixed else []
        bgcmd = [BG, "search"] + bgf + [pat, root, "--index", "--json", "--budget", "0", "--max-files", "0", "--max-per-file", "0"]
        rgcmd = ["rg", "--no-messages"] + (["-F"] if fixed else []) + [pat, root]
        e = {}
        e["bloodgrep_json_ms"] = median_ms(bgcmd, 5, env=BG_ENV); _, p = run(bgcmd, env=BG_ENV); e["bloodgrep_bytes"] = len(p.stdout.encode())
        if AVAIL["rg"]:
            e["rg_full_ms"] = median_ms(rgcmd, 5); _, p = run(rgcmd); e["rg_bytes"] = len(p.stdout.encode())
            print(f"  full {qlabel}: bg {e['bloodgrep_json_ms']:.0f} ms/{e['bloodgrep_bytes']} B | rg {e['rg_full_ms']:.0f} ms/{e['rg_bytes']} B", flush=True)
        else:
            e["rg_full_ms"] = "NOT AVAILABLE"
            print(f"  full {qlabel}: bg {e['bloodgrep_json_ms']:.0f} ms/{e['bloodgrep_bytes']} B | rg NOT AVAILABLE", flush=True)
        q[qlabel] = e
    cdata["full_output"] = q
    # incremental bloodgrep con 10 archivos tocados (al final: muta el corpus)
    touched = []
    for dirpath, _, files in os.walk(root):
        if ".git" in dirpath or ".bloodgrep" in dirpath or ".tgrep" in dirpath:
            continue
        for f in sorted(files):
            if f.endswith((".rs", ".py")):
                touched.append(os.path.join(dirpath, f))
        if len(touched) >= 10:
            break
    touched = touched[:10]
    for path in touched:
        with open(path, "a") as fh: fh.write("\n// bench touch\n")
    ms, _ = run([BG, "index", root, "--no-daemon"], env=BG_ENV); cdata["index"]["bloodgrep_incr_10_ms"] = ms
    for path in touched:
        with open(path) as fh: data = fh.read()
        with open(path, "w") as fh: fh.write(data.replace("\n// bench touch\n", ""))
    run([BG, "index", root, "--no-daemon"], env=BG_ENV)  # deja el índice consistente con el contenido restaurado
    print(f"bloodgrep incremental 10 tocados: {ms:.0f} ms", flush=True)
    results["corpora"][cname] = cdata
    with open(OUT, "w") as fh: json.dump(results, fh, indent=1)
finally:
    run([BG, "daemon", "stop"], env=BG_ENV)
    shutil.rmtree(RT_DIR, ignore_errors=True)

print(f"\nRAW -> {OUT}")
