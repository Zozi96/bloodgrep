#!/usr/bin/env python3
"""Turn raw benchmark output into a run the docs site draws by itself.

  python3 bench/bench_popular.py popular.json
  python3 bench/bench_v03.py ./spoor --json axes.json
  python3 bench/publish.py popular.json axes.json --title "spoor 0.4.0 on a laptop"

Takes the JSON of bench_popular.py and bench_v03.py, one or both, and writes
one file in website/data/benchmarks/. The site picks it up on the next build:
no page needs an edit. The format is described in the README of that folder.
Results from other scripts can be written in that format by hand.
"""
import argparse
import datetime
import json
import os
import platform
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "website" / "data" / "benchmarks"

QUERY = {"needle": "needle", "regex": "regex", "broad": "broad", "ubiquitous": "ubiquitous",
         "no-literal": "no literal", "nolit": "no literal", "fixed": "fixed", "zero": "no match"}
POPULAR = [("spoor-daemon", "spoor", "spoor"), ("spoor-disk", "spoor, no daemon", "spoor"),
           ("spoor-scan", "spoor, no index", "spoor"), ("rg", "ripgrep", "ripgrep"),
           ("grep-r", "grep -r", "grep"), ("git-grep", "git grep", "git grep"), ("ag", "ag", "ag"),
           ("ugrep", "ugrep", "ugrep"), ("tgrep-disk", "tgrep, disk", "tgrep"),
           ("tgrep-serve", "tgrep, server", "tgrep")]
AXES = [("spoor_daemon", "spoor", "spoor"), ("spoor_disk", "spoor, no daemon", "spoor"),
        ("spoor_scan", "spoor, no index", "spoor"), ("rg", "ripgrep", "ripgrep"),
        ("bgrep", "bgrep", "bgrep"), ("tgrep", "tgrep", "tgrep")]
FINDERS = [("spoor_files_ram", "spoor files", "spoor"), ("find", "find", "find"),
           ("fd", "fd", "fd"), ("bfd", "bfd", "bfd")]


def number(value):
    """A measurement, or None for 'NOT AVAILABLE', errors and gaps."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return round(value, 2) if isinstance(value, float) else value


def column(id, label, tool=None, unit=None):
    return {k: v for k, v in dict(id=id, label=label, tool=tool, unit=unit).items() if v}


def row(label, values, **more):
    return {"label": label, **{k: v for k, v in more.items() if v is not None}, "values": values}


def compare(id, topic, title, tools, rows, **more):
    """A tool-by-tool table without the tools that never ran."""
    used = [t for t in tools if any(r["values"].get(t[0]) is not None for r in rows)]
    for r in rows:
        r["values"] = {t[0]: r["values"].get(t[0]) for t in used}
    race = more.pop("race", False) and any(t[2] != "spoor" for t in used)
    return {"id": id, "topic": topic, "title": title, **more, "scale": "row",
            **({"race": True} if race else {}),
            "columns": [column(*t) for t in used], "rows": rows}


def query_label(id):
    n, _, kind = id.replace("_", "-").partition("-")
    return f"{n} {next((v for k, v in QUERY.items() if kind.startswith(k)), kind.replace('-', ' '))}"


def megabytes(size):
    return f"{size / 1e6:,.0f} MB" if size >= 1e7 else f"{size / 1e6:.1f} MB"


def times(query, blind):
    """Times per tool, without tools that found nothing where spoor did. Their
    speed means nothing: `git grep` outside a repository fails in 1 ms."""
    found = {k: len(v) for k, v in query["files"].items()}
    return {k: None if k in blind or (found.get("spoor-daemon") and not found.get(k)) else number(v)
            for k, v in query["times_ms"].items()}


def from_popular(raw):
    corpora, tables = {}, []
    names = {"synthetic-51k": ("synthetic", "Synthetic"), "django-real": ("django", "Django")}
    for name, data in raw["corpora"].items():
        id, label = names.get(name, (re.sub(r"[^a-z0-9]+", "-", name.lower()), name))
        if id == "synthetic":
            label += f" {round(data['files'] / 1000)}k" if data["files"] >= 1000 else f" {data['files']}"
        corpora[id] = {"label": label, "detail": f"{data['files']:,} files, {megabytes(data['bytes'])}"}
        queries = data["queries"].values()
        blind = {t[0] for t in POPULAR if not any(q["files"].get(t[0]) for q in queries)
                 and any(q["files"].get("spoor-daemon") for q in queries)}
        tables.append(compare(
            f"search-{id}", "search", f"{label}, search time", POPULAR,
            [row(query_label(q), times(d, blind), query=d["pattern"],
                 files=len(d["files"].get("spoor-daemon", []))) for q, d in data["queries"].items()],
            corpus=id, unit="ms", race=True))
        ix = data["index"]
        costs = [("cold_build", "Cold build", "ms", "spoor_build_ms", "tgrep_build_ms"),
                 ("reindex", "Re-index, no changes", "ms", "spoor_incr_nochange_ms", "tgrep_reindex_ms"),
                 ("incremental", "Re-index, 10 files changed", "ms", "spoor_incr_10_ms", None),
                 ("index_size", "Index size", "bytes", "spoor_size", "tgrep_size")]
        tables.append(compare(
            f"index-{id}", "index", label, [("spoor", "spoor", "spoor"), ("tgrep", "tgrep", "tgrep")],
            [row(text, {"spoor": number(ix.get(a)), "tgrep": number(ix.get(b))}, id=key, unit=unit)
             for key, text, unit, a, b in costs if number(ix.get(a)) is not None], corpus=id))
    return corpora, tables


def from_axes(raw):
    corpora, tables = {}, []
    a1, a2, a3, a4 = (raw[f"axis{n}"] for n in range(1, 5))
    size = {"small500": raw["corpora"]["small_n"], "large7k": raw["corpora"]["large_n"]}
    label = {"small500": f"Polyglot {size['small500']:,}", "large7k": f"Polyglot {size['large7k']:,}"}
    for id, data in reversed(list(a1["corpora"].items())):
        corpora[id] = {"label": label[id], "detail": f"{size[id]:,} generated files in 5 languages"}
        tables.append(compare(
            f"search-{id}", "search", f"{label[id]}, search time", AXES,
            [row(query_label(q["id"]), {k: number(m.get("median_ms")) for k, m in q["modes"].items()},
                 query=q["pattern"], files=q["modes"]["spoor_daemon"].get("lines")) for q in data["queries"]],
            corpus=id, unit="ms", race=True))
    tables.append(compare(
        "find-files", "search", "Listing files by name", FINDERS,
        [row(label[id], {k: number(m.get("median_ms")) for k, m in data.items()})
         for id, data in a1["find_files"].items()], unit="ms"))

    kinds = [("v2", "spoor JSON v2", "spoor"), ("v1", "spoor JSON v1", "spoor"), ("rg", "`rg -n`", "ripgrep")]
    tables.append(compare(
        "json-size", "agents", "Tokens returned per search", kinds,
        [row(r["id"], {k: number(r.get(f"{k}_tokens")) for k, _, _ in kinds}, query=r["pattern"])
         for r in a1["json_tokens"]["rows"]], unit="tokens",
        note="spoor keeps to its default 2,000-token budget; `rg -n` prints everything."))

    ib, rss = a2["index_bytes"], a2.get("daemon_rss") or {}
    build = [("Cold build, graph included", a2["cold_build_ms"], "ms"), ("Search index", ib["base_bgi"], "bytes"),
             ("Graph", ib["graph_bgi"], "bytes"), ("Both", ib["total_bytes"], "bytes"),
             ("`spoor status`", a2["status_median_ms"], "ms"), ("Daemon memory (VmRSS)", rss.get("vm_rss_kb"), "kB"),
             ("Live graph equals a full rebuild", a2["mutations_7"]["score"].replace("/", " of "), None)]
    tables.append({"id": "graph-build", "topic": "graph", "title": f"Building the graph, {label['large7k']}",
                   "columns": [column("spoor", "spoor", "spoor")],
                   "rows": [row(t, {"spoor": v}, unit=u) for t, v, u in build if v is not None]})
    tables.append({"id": "graph-queries", "topic": "graph", "scale": "column",
                   "title": f"Graph queries over MCP, {label['large7k']}",
                   "columns": [column("first", "First call", unit="ms"), column("ms", "Median", unit="ms"),
                               column("range", "Min–max (ms)"), column("bytes", "Output", unit="bytes"),
                               column("tokens", "Tokens", unit="tokens")],
                   "rows": [row(name, {"first": q["first_call_ms"], "ms": q["median_ms"],
                                       "range": f"{q['min_ms']:.2f}–{q['max_ms']:.2f}", "bytes": q["bytes"],
                                       "tokens": q["tokens"]} if q.get("ok") else {"ms": "failed"})
                            for name, q in a2["warm_mcp_queries"].items()]})
    outcome = [column("ok", "Result"), column("ms", "Time", unit="ms"), column("tokens", "Tokens", unit="tokens")]
    if a3.get("status") == "measured":
        tables.append({"id": "edits", "topic": "versions", "title": "Structured edits and deletions",
                       "columns": outcome,
                       "rows": [row(name, {"ok": "PASS" if e["ok"] else "FAIL", "ms": e["ms"],
                                           "tokens": e.get("tokens")})
                                for name, e in a3.items() if isinstance(e, dict)]})
    tables.append({"id": "tasks", "topic": "agents", "title": "Fifteen tasks over MCP", "scale": "column",
                   "note": f"{a4['passed']} of {a4['total_tasks']} passed: {a4['output_tokens']:,} output tokens plus "
                           f"{a4['schema_tokens']:,} for the list of {a4['tool_count']} tools, "
                           f"{a4['total_ms']:,.1f} ms in all.",
                   "columns": outcome,
                   "rows": [row(t["desc"], {"ok": t["status"].upper(), "ms": t["ms"], "tokens": t["tokens"]}
                                if t["status"] != "skipped" else {"ok": "skipped"}) for t in a4["tasks"]]})
    return corpora, tables


def dump(value, indent=0):
    """JSON with one line per column, row and corpus, so diffs stay readable."""
    pad = "  " * (indent + 1)
    flat = json.dumps(value, ensure_ascii=False)
    if not isinstance(value, (dict, list)) or not value or "values" in value or \
            not any(isinstance(v, (dict, list)) for v in (value.values() if isinstance(value, dict) else value)):
        return flat
    if isinstance(value, dict):
        body = [f"{pad}{json.dumps(k)}: {dump(v, indent + 1)}" for k, v in value.items()]
        return "{\n" + ",\n".join(body) + "\n" + "  " * indent + "}"
    return "[\n" + ",\n".join(pad + dump(v, indent + 1) for v in value) + "\n" + "  " * indent + "]"


def this_machine():
    model = platform.processor() or platform.machine()
    try:
        model = re.search(r"model name\s*: (.+)", Path("/proc/cpuinfo").read_text())[1]
    except (OSError, TypeError):
        pass
    return f"{model}, {os.cpu_count()} CPUs, {platform.system()} {platform.machine()}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", nargs="+", help="JSON written by bench_popular.py or bench_v03.py")
    ap.add_argument("--title", required=True, help="heading of the run on the site")
    ap.add_argument("--release", help="first release with the measured code (default: the binary's version)")
    ap.add_argument("--build", help="what was measured (default: the binary's version)")
    ap.add_argument("--machine", help="CPU, memory and system (default: from the raw file, or this computer)")
    ap.add_argument("--method", help="how it was measured (default: written from the raw file)")
    ap.add_argument("--source", help="heading anchor in BENCHMARKS.md with the write-up")
    ap.add_argument("--date", default=datetime.date.today().isoformat(), help="YYYY-MM-DD, default today")
    ap.add_argument("--out", type=Path, default=DATA, help=argparse.SUPPRESS)
    args = ap.parse_args()

    corpora, tables, tools, versions, machine, runs = {}, [], [], set(), args.machine, set()
    for name in args.raw:
        with open(name, encoding="utf-8") as fh:
            raw = json.load(fh)
        if raw.get("schema") == "spoor.bench_v03/v1":
            env = raw["environment"]
            runs.add(raw["runs"])
            versions.add(env["spoor_version"])
            tools += [v["version"] for v in env["rivals"].values() if v["installed"]]
            machine = machine or f"{env['cpu_model']}, {env['cpu_count']} CPUs, {env['mem_gb']} GiB RAM, {env['os']}"
            found, made = from_axes(raw)
        elif "tools_versions" in raw:
            versions.add(raw["tools_versions"]["spoor"])
            runs.add(raw.get("runs"))
            tools += [v for k, v in raw["tools_versions"].items() if k != "spoor" and not v.startswith("ERROR")]
            found, made = from_popular(raw)
        else:
            sys.exit(f"error: {name} was not written by bench_popular.py or bench_v03.py")
        corpora.update(found)
        tables += made
    if len(runs) > 1 and not args.method:
        sys.exit("error: these files used a different number of runs; describe it with --method")
    if len(versions) > 1:
        sys.exit(f"error: these files measure different builds: {', '.join(sorted(versions))}")
    if not tables:
        sys.exit("error: the raw files hold no results")

    build = versions.pop()
    release = args.release or (re.search(r"\d+\.\d+\.\d+", build) or [None])[0]
    if not release:
        sys.exit(f"error: no version in {build!r}; pass --release")
    run = {"schema": "spoor.bench/v1", "title": args.title, "date": args.date, "release": release,
           "build": args.build or build, "machine": machine or this_machine(),
           "method": args.method or f"Median{f' of {min(runs)} runs' if runs and None not in runs else ''} after 1 warmup, warm cache. "
                                    f"{', '.join(dict.fromkeys(tools))}.",
           **({"source": args.source} if args.source else {}), "corpora": corpora, "tables": tables}

    slug = re.sub(r"[^a-z0-9.]+", "-", args.title.lower()).strip("-.")
    taken = [int(p.name[11:13]) for p in args.out.glob(f"{args.date}-[0-9][0-9]-*.json")]
    path = args.out / f"{args.date}-{max(taken, default=0) + 1:02}-{slug}.json"
    path.write_text(dump(run) + "\n", encoding="utf-8")
    print(f"wrote {path}\ncheck it with: cd website && npm run build")


if __name__ == "__main__":
    main()
