#!/usr/bin/env python3
"""Generate the README artwork: hero, benchmark charts and architecture, light and dark.

GitHub strips web fonts from SVG images, so all text is converted to outlines.

    npm i --prefix /tmp/fonts @fontsource/anton @fontsource/ibm-plex-sans @fontsource/ibm-plex-mono
    pip install fonttools
    python3 docs/assets/generate.py /tmp/fonts/node_modules/@fontsource

Benchmark numbers are read from website/data/benchmarks, the data behind the docs
site. The few that are only in BENCHMARKS.md are named constants below.
"""

import json
import math
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parent
RUNS = OUT.parents[1] / "website/data/benchmarks"

FONT_FILES = {
    "display": "anton/files/anton-latin-400-normal.woff",
    "sans": "ibm-plex-sans/files/ibm-plex-sans-latin-400-normal.woff",
    "bold": "ibm-plex-sans/files/ibm-plex-sans-latin-600-normal.woff",
    "mono": "ibm-plex-mono/files/ibm-plex-mono-latin-500-normal.woff",
}

THEMES = {
    "dark": dict(
        ground="#0a0a0a", surface="#161414", ink="#f4f2ee", soft="#a8a29a", line="#3a3433",
        grass="#5d5551", red="#dc1f3a", stamp="#e82843", on_stamp="#0a0a0a", mark="#8c847d",
    ),
    "light": dict(
        ground="#f5f2ec", surface="#e9e4da", ink="#111010", soft="#59534c", line="#bcb4a7",
        grass="#a89e90", red="#c81832", stamp="#c41630", on_stamp="#fcfaf6", mark="#857c70",
    ),
}

PAW = (
    '<ellipse cx="17.5" cy="43" rx="8.2" ry="12.2" transform="rotate(-26 17.5 43)"/>'
    '<ellipse cx="38" cy="25.5" rx="8.6" ry="13.2" transform="rotate(-10 38 25.5)"/>'
    '<ellipse cx="62" cy="25.5" rx="8.6" ry="13.2" transform="rotate(10 62 25.5)"/>'
    '<ellipse cx="82.5" cy="43" rx="8.2" ry="12.2" transform="rotate(26 82.5 43)"/>'
    '<path d="M50 45C62 45 71 57 75 71C78 81.5 71 89 61 87C56 86 54 83 50 83'
    'C46 83 44 86 39 87C29 89 22 81.5 25 71C29 57 38 45 50 45Z"/>'
)


class Type:
    """Sets text as outlines. Each glyph is defined once and reused."""

    def __init__(self, root: Path):
        self.fonts = {k: TTFont(root / f) for k, f in FONT_FILES.items()}
        self.used = {}

    def take_defs(self):
        """The glyphs used since the last call, as <defs>."""
        defs = "".join(f'<path id="{gid}" d="{d}"/>' for gid, d in self.used.values() if d)
        self.used = {}
        return f"<defs>{defs}</defs>\n"

    def _define(self, name, font):
        key = (font, name)
        if key not in self.used:
            glyph_set = self.fonts[font].getGlyphSet()
            pen = SVGPathPen(glyph_set, ntos=lambda v: str(round(v)))
            glyph_set[name].draw(TransformPen(pen, (1, 0, 0, -1, 0, 0)))
            self.used[key] = (f"g{len(self.used)}", pen.getCommands())
        return self.used[key]

    def _glyphs(self, text, font):
        f = self.fonts[font]
        cmap, hmtx = f.getBestCmap(), f["hmtx"]
        for ch in text:
            name = cmap.get(ord(ch))
            if name is None:
                raise SystemExit(f"{font} has no glyph for {ch!r}")
            yield name, hmtx[name][0]

    def width(self, text, size, font="sans"):
        upm = self.fonts[font]["head"].unitsPerEm
        return sum(w for _, w in self._glyphs(text, font)) * size / upm

    def __call__(self, text, x, y, size, fill, font="sans", anchor="start", attrs=""):
        scale = size / self.fonts[font]["head"].unitsPerEm
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * self.width(text, size, font)
        uses, cx = [], 0
        for name, advance in self._glyphs(text, font):
            gid, outline = self._define(name, font)
            if outline:
                uses.append(f'<use href="#{gid}" x="{cx}"/>')
            cx += advance
        return (
            f'<g {attrs}><g fill="{fill}" transform="translate({x:.1f} {y}) scale({scale:.5f})">'
            + "".join(uses) + "</g></g>"
        )


def noise(n):
    s = math.sin(n * 127.1 + 311.7) * 43758.5453
    return s - math.floor(s)


def svg(w, h, label, style, body, ground):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{label}">\n<style>{style}'
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>\n"
        f'<clipPath id="frame"><rect width="{w}" height="{h}" rx="14"/></clipPath>\n'
        f'<g clip-path="url(#frame)"><rect width="{w}" height="{h}" fill="{ground}"/>\n'
        + "\n".join(body)
        + "\n</g></svg>\n"
    )


def hero(t, c):
    W, H = 1200, 520
    body = []

    # One stroke per file of the 2,502-file demo repository, combed in a wave.
    x0, bands, files = 560, 12, 2502
    fw = W - x0
    cols = round(math.sqrt(files * fw / H))
    rows = math.ceil(files / cols)
    px, py = fw / cols, H / rows
    strokes = [[] for _ in range(bands)]
    for i in range(files):
        col, row = i % cols, i // cols
        x = x0 + (col + 0.5 + (noise(i) - 0.5) * 0.75) * px
        y = (row + 0.62 + (noise(i + 9000) - 0.5) * 0.7) * py
        size = min(px, py) * (0.68 + noise(i + 4000) * 0.75) * 1.05
        lie = -math.pi / 2 + 0.42 * math.sin(x * 0.0085 + 0.6) + 0.3 * math.cos(y * 0.012 + x * 0.004)
        dx, dy = math.cos(lie) * size, math.sin(lie) * size
        strokes[min(bands - 1, int(col / cols * bands))].append(
            f"M{x - dx / 2:.0f} {y - dy / 2:.0f}l{dx:.1f} {dy:.1f}"
        )
    body.append(
        '<linearGradient id="fade"><stop offset="0" stop-color="#000"/><stop offset=".22" stop-color="#fff"/></linearGradient>'
        f'<mask id="edge"><rect x="{x0}" width="{fw}" height="{H}" fill="url(#fade)"/></mask>'
    )
    body.append(f'<g mask="url(#edge)" stroke="{c["grass"]}" stroke-width="1.5" stroke-linecap="round">')
    for b, group in enumerate(strokes):
        body.append(f'<path class="g" style="animation-delay:{b * 55}ms" d="{"".join(group)}"/>')
    body.append("</g>")

    # Prints along two curves, alternating sides, landing one after another.
    hits = [((820, 176), "api.py"), ((1016, 336), "refunds.py")]
    legs = [((600, 500), (710, 450), hits[0][0]), (hits[0][0], (985, 178), hits[1][0])]
    side, delay = 1, 900
    for leg, (p0, p1, p2) in enumerate(legs):
        def at(u):
            return tuple((1 - u) ** 2 * a + 2 * u * (1 - u) * b + u * u * d for a, b, d in zip(p0, p1, p2))
        prev, walked = p0, 0
        for k in range(1, 401):
            p = at(k / 400)
            walked += math.dist(p, prev)
            if walked >= 34:
                walked = 0
                a = math.atan2(p[1] - prev[1], p[0] - prev[0])
                qx, qy = p[0] - math.sin(a) * 11 * side, p[1] + math.cos(a) * 11 * side
                side = -side
                if math.dist((qx, qy), p2) > 30:
                    body.append(
                        f'<g transform="translate({qx:.1f} {qy:.1f}) rotate({math.degrees(a) + 90:.0f})">'
                        f'<g class="p" style="animation-delay:{delay}ms"><circle r="18" fill="{c["ground"]}" opacity=".85"/>'
                        f'<g fill="{c["red"]}" transform="scale(.34) translate(-50 -52)">{PAW}</g></g></g>'
                    )
                    delay += 85
            prev = p
        (hx, hy), name = hits[leg]
        tw = t.width(name, 22, "mono") + 26
        body.append(
            f'<g class="h" style="animation-delay:{delay}ms">'
            f'<path stroke="{c["red"]}" stroke-width="3" d="M{hx} {hy + 14}V{hy - 28}"/>'
            f'<rect x="{hx - 2}" y="{hy - 64}" width="{tw:.0f}" height="38" fill="{c["ink"]}"/>'
            + t(name, hx + 11, hy - 38, 22, c["ground"], "mono")
            + "</g>"
        )
        delay += 260

    body.append(f'<g fill="{c["red"]}" transform="translate(52 38) scale(.5)">{PAW}</g>')
    body.append(t("spoor", 112, 80, 38, c["ink"], "bold"))
    for n, (line, y) in enumerate((("CODE SEARCH", 216), ("YOUR AGENT", 336), ("CAN", 460))):
        body.append(t(line, 56, y, 112, c["ink"], "display", attrs=f'class="t" style="animation-delay:{n * 80}ms"'))
    sx = 56 + t.width("CAN", 112, "display") + 34
    sw = t.width("AFFORD", 112, "display") + 34
    body.append(
        '<filter id="worn" x="-5%" y="-15%" width="110%" height="130%"><feTurbulence type="fractalNoise" '
        'baseFrequency=".045 .07" numOctaves="2" seed="19" result="n"/><feDisplacementMap in="SourceGraphic" '
        'in2="n" scale="5" xChannelSelector="R" yChannelSelector="G"/></filter>'
        f'<g transform="rotate(-2 {sx + sw / 2:.0f} 412)"><g class="s">'
        f'<rect x="{sx:.0f}" y="354" width="{sw:.0f}" height="122" rx="3" fill="{c["stamp"]}" filter="url(#worn)"/>'
        + t("AFFORD", sx + 17, 460, 112, c["on_stamp"], "display")
        + "</g></g>"
    )
    style = (
        ".g{animation:g .7s ease-out backwards}@keyframes g{from{opacity:.12}}"
        ".t{animation:t .6s cubic-bezier(.15,.9,.25,1) backwards}@keyframes t{from{opacity:0;transform:translateY(40px)}}"
        ".s,.p,.h{transform-box:fill-box;transform-origin:center}"
        ".s{animation:s .5s .5s cubic-bezier(.2,1.2,.35,1) backwards}@keyframes s{from{opacity:0;transform:scale(1.6) rotate(8deg)}}"
        ".p{animation:p .22s ease-out backwards}@keyframes p{from{opacity:0;transform:scale(1.9)}}"
        ".h{animation:h .35s cubic-bezier(.2,1.3,.4,1) backwards}@keyframes h{from{opacity:0;transform:translateY(16px)}}"
    )
    return svg(W, H, "spoor: code search your agent can afford", style, body, c["ground"])


def table(run, table_id):
    """Rows of one published table, as {row label: values}."""
    path = next(RUNS.glob(f"*-{run}.json"))
    tables = {x["id"]: x for x in json.loads(path.read_text())["tables"]}
    return {r["label"]: r["values"] for r in tables[table_id]["rows"]}


# Measured, but stated only in BENCHMARKS.md ("Rivals post-fix" and "Graphify").
GRAPHIFY_IMPACT_BYTES = 66583

TOOLS = [("spoor", "spoor"), ("tgrep", "tgrep"), ("bgrep", "bgrep"), ("git-grep", "git grep"),
         ("ugrep", "ugrep"), ("rg", "ripgrep"), ("grep", "grep -r"), ("ag", "ag")]

CHART_STYLE = (
    ".r{transform-box:fill-box;transform-origin:0 50%;animation:r .8s cubic-bezier(.2,.8,.3,1) backwards}"
    "@keyframes r{from{transform:scaleX(0)}}"
    ".p{transform-box:fill-box;transform-origin:center;animation:p .3s cubic-bezier(.2,1.4,.4,1) backwards}"
    "@keyframes p{from{opacity:0;transform:scale(2)}}"
)


def duration(ms, unit=True):
    """1.234 -> 1.2 ms, 1234 -> 1.23 s."""
    if ms >= 1000:
        return f"{ms / 1000:,.2f} s" if ms < 10000 else f"{ms / 1000:,.1f} s"
    return (f"{ms:.1f}" if ms < 100 else f"{ms:.0f}") + (" ms" if unit else "")


def log_axis(t, c, x, w, top, bottom, lo, hi):
    """Recessive decade lines and their labels. Returns (marks, ms -> x)."""
    def at(v):
        return x + w * (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
    marks = []
    for e in range(math.ceil(math.log10(lo)), math.floor(math.log10(hi)) + 1):
        v = 10 ** e
        marks.append(f'<path stroke="{c["line"]}" d="M{at(v):.1f} {top}V{bottom}"/>')
        marks.append(t(f"{v // 1000} s" if v >= 1000 else f"{v} ms", at(v), bottom + 26, 19, c["soft"], "sans", "middle"))
    return marks, at


def paw(c, x, y, scale, turn=0):
    return f'<g fill="{c["red"]}" transform="translate({x:.1f} {y:.1f}) rotate({turn}) scale({scale}) translate(-50 -52)">{PAW}</g>'


def bench(t, c):
    """Every search tool on two corpora. One dot per query."""
    released = {"django": table("v0.3.0", "search-django"), "synthetic": table("v0.3.0", "search-synthetic")}
    latest = {k: table("v0.3.0-postfix", f"search-{k}") for k in released}
    times = {
        corpus: {tool: [row[tool] for row in (released if tool == "bgrep" else latest)[corpus].values() if tool in row]
                 for tool, _ in TOOLS}
        for corpus in latest
    }
    worst = min(rg / own for runs in times.values() for own, rg in zip(runs["spoor"], runs["rg"]))
    best = max(rg / own for runs in times.values() for own, rg in zip(runs["spoor"], runs["rg"]))
    size = table("v0.3.0", "index-synthetic")["Index size"]
    build = table("v0.3.0-postfix", "guardrails")["Cold build \u2014 Django"]["b"]
    rival_build = table("v0.3.0", "codegraph")["Cold index build"]["codegraph"]
    figures = [
        (f"{worst:.1f}\u00d7", "faster than ripgrep, at worst", f"and {best:.0f}\u00d7 at best, once indexed", 56),
        (f"{size['tgrep'] / size['spoor']:.1f}\u00d7", "smaller index than tgrep", f"{size['spoor'] / 1e6:.1f} vs {size['tgrep'] / 1e6:.1f} MB, graph included", 446),
        (f"{rival_build / float(build.split()[0]):.0f}\u00d7", "faster to build than CodeGraph", f"{build} vs {rival_build / 1000:.0f} s on Django", 820),
    ]
    body = []
    for i, (big, label, note, x) in enumerate(figures):
        body.append(t(big, x, 136, 104, c["red"] if i == 0 else c["ink"], "display"))
        body.append(t(label, x, 178, 23, c["ink"], "bold"))
        body.append(t(note, x, 208, 20, c["soft"]))

    x, w, y, step = 212, 700, 284, 40
    for corpus, title in (("django", "Django: 7,109 files, 110 MB"), ("synthetic", "Synthetic 51k: 51,008 files, 168 MB")):
        rows = [(tool, name, times[corpus][tool]) for tool, name in TOOLS if times[corpus][tool]]
        body.append(t(title, 56, y, 25, c["ink"], "bold"))
        top = y + 22
        bottom = top + step * len(rows)
        marks, at = log_axis(t, c, x, w, top, bottom, 1, 10000)
        body += marks
        for n, (tool, name, values) in enumerate(rows):
            cy, own = top + step * n + step / 2, tool == "spoor"
            color, delay = c["red"] if own else c["mark"], n * 0.07
            lo, hi = min(values), max(values)
            if own:
                body.append(f'<rect x="40" y="{cy - step / 2}" width="1120" height="{step}" rx="4" fill="{c["surface"]}"/>')
                body.append(paw(c, 68, cy, 0.26, 90))
            body.append(t(name, 90 if own else 56, cy + 7, 21, c["ink"], "bold" if own else "sans"))
            body.append(f'<rect class="r" style="animation-delay:{delay:.2f}s" x="{at(lo):.1f}" y="{cy - 2}" '
                        f'width="{at(hi) - at(lo):.1f}" height="4" rx="2" fill="{color}" opacity=".45"/>')
            for q, v in enumerate(values):
                body.append(f'<circle class="p" style="animation-delay:{delay + 0.25 + q * 0.07:.2f}s" cx="{at(v):.1f}" cy="{cy}" r="7.5" '
                            f'fill="{color}" stroke="{c["surface"] if own else c["ground"]}" stroke-width="2"/>')
            low = duration(lo, unit=hi >= 1000)
            body.append(t(f"{low} \u2013 {duration(hi)}", 1144, cy + 7, 20, c["ink"] if own else c["soft"], "bold" if own else "sans", "end"))
        y = bottom + 84
    y -= 14
    body.append(t("One dot per query, five queries, from a rare name to a pattern in every file. Log scale: each line is 10\u00d7 slower.", 56, y, 19, c["soft"]))
    body.append(t("spoor 0.3.0, warm daemon, file names only. tgrep prints whole lines. bgrep is from the previous build's run.", 56, y + 28, 19, c["soft"]))
    label = (f"Search times of eight tools on two repositories. spoor answers in 3 to 10 ms on Django and 2 to 79 ms on "
             f"51,008 files, {worst:.1f} to {best:.0f} times faster than ripgrep")
    return svg(1200, round(y + 60), label, CHART_STYLE, body, c["ground"])


def projects(t, c):
    """Real repositories by size: search stays put while the build grows."""
    search, index = table("v0.3.0-postfix", "languages-search"), table("v0.3.0-postfix", "languages-index")
    rows = [(name, index[name]["files"], search[name]["n"], index[name]["noop"], index[name]["build"]) for name in index]
    limits = table("v0.3.0-postfix", "guardrails")
    rows.append(("Django (Python)", 7109, table("v0.3.0-postfix", "search-django")["Q1 needle"]["spoor"],
                 *(float(limits[f"{k} \u2014 Django"]["b"].split()[0]) for k in ("No-op re-index", "Cold build"))))
    rows.sort(key=lambda r: r[1])
    x, w, top, step = 452, 480, 196, 42
    bottom = top + step * len(rows)
    body = [t(f"{len(rows)} open-source projects, smallest to largest", 56, 66, 30, c["ink"], "bold")]
    # Legend.
    body.append(f'<circle cx="64" cy="105" r="8" fill="{c["red"]}"/>' + t("search for a rare name", 82, 112, 20, c["soft"]))
    body.append(f'<circle cx="326" cy="105" r="6.5" fill="none" stroke="{c["mark"]}" stroke-width="3"/>' + t("re-index, nothing changed", 344, 112, 20, c["soft"]))
    body.append(f'<rect x="606" y="98" width="14" height="14" rx="2" fill="{c["ink"]}"/>' + t("first index, code graph included", 630, 112, 20, c["soft"]))
    body.append(t("files", 420, 178, 19, c["soft"], "sans", "end"))
    body.append(t("search", 1040, 178, 19, c["soft"], "sans", "end"))
    body.append(t("first index", 1144, 178, 19, c["soft"], "sans", "end"))
    marks, at = log_axis(t, c, x, w, top, bottom, 1, 60000)
    body += marks
    for n, (name, files, needle, noop, build) in enumerate(rows):
        cy, delay = top + step * n + step / 2, n * 0.05
        project, _, language = name.partition(" (")
        body.append(t(project, 56, cy + 7, 21, c["ink"], "bold"))
        if language:
            body.append(t(language.rstrip(")"), 56 + t.width(project, 21, "bold") + 10, cy + 7, 19, c["soft"]))
        body.append(t(f"{files:,}", 420, cy + 7, 20, c["ink"], "sans", "end"))
        body.append(f'<rect class="r" style="animation-delay:{delay:.2f}s" x="{at(needle):.1f}" y="{cy - 1.5}" '
                    f'width="{at(build) - at(needle):.1f}" height="3" fill="{c["line"]}"/>')
        body.append(f'<circle class="p" style="animation-delay:{delay + 0.4:.2f}s" cx="{at(noop):.1f}" cy="{cy}" r="6.5" fill="{c["ground"]}" stroke="{c["mark"]}" stroke-width="3"/>')
        body.append(f'<rect class="p" style="animation-delay:{delay + 0.6:.2f}s" x="{at(build) - 8:.1f}" y="{cy - 8}" width="16" height="16" rx="3" fill="{c["ink"]}" stroke="{c["ground"]}" stroke-width="2"/>')
        body.append(f'<circle class="p" style="animation-delay:{delay + 0.2:.2f}s" cx="{at(needle):.1f}" cy="{cy}" r="9" fill="{c["red"]}" stroke="{c["ground"]}" stroke-width="2"/>')
        body.append(t(duration(needle), 1040, cy + 7, 20, c["ink"], "bold", "end"))
        body.append(t(duration(build), 1144, cy + 7, 20, c["soft"], "sans", "end"))
    y = bottom + 66
    body.append(t("Log scale: each line is 10\u00d7 slower. spoor 0.3.0, warm daemon, on 4 shared vCPUs.", 56, y, 19, c["soft"]))
    slow, big = max(r[2] for r in rows), rows[-1]
    label = (f"spoor on {len(rows)} open-source projects, from {rows[0][1]} to {big[1]:,} files. A search for a rare name takes "
             f"{min(r[2] for r in rows):.0f} to {slow:.0f} ms at every size; the first index takes {duration(rows[0][4])} to {duration(big[4])}")
    return svg(1200, y + 34, label, CHART_STYLE, body, c["ground"])


def graph(t, c):
    """Three code graphs on Django: six measures, each with its own scale."""
    rival, other = table("v0.3.0", "codegraph"), table("v0.3.0-postfix", "graphify")
    gy, own = other["Graphify 0.9.133"], other["spoor 0.3.0 post-fix"]

    def size(b):
        return f"{b / 1e6:,.1f} MB"

    def tokens(b):
        return f"{b // 4:,} tokens"

    def pair(row):
        return rival[row]["spoor"], rival[row]["codegraph"]

    panels = [
        ("Build the graph", "from nothing", (own["build"], rival["Cold index build"]["codegraph"], gy["build"]), duration),
        ("Size on disk", "index and graph", (own["size"], rival["Index size"]["codegraph"], gy["size"]), size),
        ("Read the answer", "impact of QuerySet", (*pair("impact QuerySet, output"), GRAPHIFY_IMPACT_BYTES), tokens),
        ("What would break?", "impact of QuerySet", (*pair("impact QuerySet"), gy["impact"]), duration),
        ("Explain a symbol", "explore QuerySet", (*pair("explore QuerySet"), gy["explore"]), duration),
        ("Who calls this?", "callers of get_response", (*pair("callers get_response"), gy["callers"]), duration),
    ]
    body = []
    for i, (title, sub, values, fmt) in enumerate(panels):
        x, y, w = 56 + (i % 3) * 384, 62 + (i // 3) * 300, 320
        body.append(t(title, x, y, 27, c["ink"], "bold"))
        body.append(t(sub, x, y + 29, 20, c["soft"]))
        for n, (name, v) in enumerate(zip(("spoor", "CodeGraph", "Graphify"), values)):
            ry, mine = y + 72 + n * 56, n == 0
            width = max(4, w * v / max(values))
            body.append(t(name, x, ry, 20, c["ink"], "bold" if mine else "sans"))
            body.append(t(fmt(v), x + w, ry, 20, c["ink"] if mine else c["soft"], "bold" if mine else "sans", "end"))
            body.append(f'<rect x="{x}" y="{ry + 10}" width="{w}" height="12" rx="3" fill="{c["surface"]}"/>')
            body.append(f'<rect class="r" style="animation-delay:{i * 0.08 + n * 0.1:.2f}s" x="{x}" y="{ry + 10}" width="{width:.1f}" height="12" rx="3" fill="{c["red"] if mine else c["mark"]}"/>')
    y = 658
    body.append(t("Django, 7,109 files. Shorter is better; each panel has its own linear scale. Tokens are bytes divided by 4.", 56, y, 19, c["soft"]))
    body.append(t("spoor 0.3.0, CodeGraph 1.6.7, Graphify 0.9.133 without its LLM step.", 56, y + 28, 19, c["soft"]))
    label = (f"Code graphs on Django. spoor builds in {duration(own['build'])}, CodeGraph in {duration(rival['Cold index build']['codegraph'])} "
             f"and Graphify in {duration(gy['build'])}; spoor also has the smallest index and the fastest answers")
    return svg(1200, y + 62, label, CHART_STYLE, body, c["ground"])


def tokens(t, c):
    """What a model has to read, spoor next to rg -n, and whether the answer is there."""
    django, sizes = table("v0.2.0-agents", "tokens"), table("v0.3.0", "json-size")
    batch = next(v for k, v in django.items() if k.startswith("Django 3-query batch"))
    # spoor's Django figures were taken again on 0.3.0 (BENCHMARKS.md, "Guardrails post-fix").
    rows = [
        ("Find a definition", "spoor def QuerySet", django["Django `def QuerySet`"]["rg"], 74),
        ("Explain a symbol", "spoor explore QuerySet", django["Django `explore QuerySet`"]["rg"], 533),
        ("Three searches at once", "spoor search --also", batch["rg"], 1928),
        ("Find the callers", "spoor callers get_response", django["Django `callers get_response`"]["rg"], 1078),
        ("A name used everywhere", "spoor search, Polyglot 7k", sizes["broad_helper_10"]["rg"], sizes["broad_helper_10"]["v2"]),
        ("A regular expression", "spoor search, Polyglot 7k", sizes["regex_handler"]["rg"], sizes["regex_handler"]["v2"]),
        ("A rare name", "spoor search, Polyglot 7k", sizes["needle_ZQX"]["rg"], sizes["needle_ZQX"]["v2"]),
    ]
    body = [t("Tokens your agent reads per question", 56, 66, 30, c["ink"], "bold")]
    body.append(f'<rect x="56" y="96" width="26" height="14" rx="3" fill="{c["red"]}"/>' + t("spoor", 92, 110, 20, c["soft"]))
    body.append(f'<rect x="170" y="96" width="26" height="14" rx="3" fill="{c["mark"]}"/>' + t("rg -n", 206, 110, 20, c["soft"], "mono"))
    x, w, y, top = 392, 600, 146, max(r[2] for r in rows)
    for n, (title, query, rg, own) in enumerate(rows):
        body.append(t(title, 56, y + 18, 22, c["ink"], "bold"))
        body.append(t(query, 56, y + 43, 17, c["soft"], "mono"))
        for k, (v, color) in enumerate(((own, c["red"]), (rg, c["mark"]))):
            width, by = max(4, w * v / top), y + 1 + k * 26
            body.append(f'<rect class="r" style="animation-delay:{n * 0.08 + k * 0.12:.2f}s" x="{x}" y="{by}" width="{width:.1f}" height="20" rx="3" fill="{color}"/>')
            body.append(t(f"{v:,}", x + width + 12, by + 17, 20, c["soft"] if k else c["ink"], "sans" if k else "bold"))
        y += 72
    y += 24
    body.append(f'<path stroke="{c["line"]}" d="M56 {y}H1144"/>')
    y += 52
    body.append(t("Is the definition in the first page?", 56, y, 30, c["ink"], "bold"))
    body.append(t("Share of 60 Django names found within a token budget, three samples.", 56, y + 32, 20, c["soft"]))
    recall = table("v0.2.0-agents", "recall")
    top = y + 62
    bottom = top + 3 * 44
    for v in (0, 25, 50, 75, 100):
        gx = x + w * v / 100
        body.append(f'<path stroke="{c["line"]}" d="M{gx:.0f} {top}V{bottom}"/>')
        body.append(t(f"{v}%", gx, bottom + 26, 19, c["soft"], "sans", "middle"))
    for n, budget in enumerate(("500", "1,000", "2,000")):
        cy = top + 44 * n + 22
        found = [recall[f"Django, seed {s}, {budget} tokens"] for s in (1, 2, 3)]
        body.append(t(f"{budget} tokens", 56, cy + 7, 21, c["ink"], "bold"))
        for key, color in (("walk", c["mark"]), ("ranked", c["red"])):
            for s, v in enumerate(f[key] for f in found):
                body.append(f'<circle class="p" style="animation-delay:{0.6 + n * 0.08 + s * 0.08:.2f}s" cx="{x + w * v / 100:.1f}" cy="{cy}" r="8" fill="{color}" stroke="{c["ground"]}" stroke-width="2"/>')
        if n == 0:
            note = "files in plain order"
            body.append(f'<rect x="{x + w * 0.30 + 16:.0f}" y="{cy - 14}" width="{t.width(note, 20) + 8:.0f}" height="28" fill="{c["ground"]}"/>')
            body.append(t(note, x + w * 0.30 + 20, cy + 7, 20, c["soft"]))
            body.append(t("spoor, ranked", x + w * 0.98 - 20, cy + 7, 20, c["ink"], "bold", "end"))
    y = bottom + 74
    body.append(t("Linear scale. Tokens are bytes divided by 4. For a rare name rg -n is the shorter answer. First-page test: spoor 0.2.0.", 56, y, 19, c["soft"]))
    label = ("Tokens an agent reads per question: 74 with spoor against 52,668 with rg -n to find a definition, 533 against 52,668 to "
             "explain a symbol. spoor puts 98 to 100% of definitions in the first page, against 21 to 60% in plain file order")
    return svg(1200, y + 34, label, CHART_STYLE, body, c["ground"])


def architecture(t, c):
    W, H = 1200, 560
    body = []
    stops = [
        ("Your agent", ["Claude Code, Codex,", "OpenCode, Grok Build,", "Antigravity, Hermes"]),
        ("CLI or MCP", ["7 tools on stdio,", "or the spoor command.", "Hooks redirect grep"]),
        ("Global daemon", ["Loopback TCP, token auth.", "Drains file events at", "query time: 0 ms lag"]),
        ("mmap index", ["Trigrams nominate files,", "the Code Graph holds", "definitions and calls"]),
        ("Verify and trim", ["Each match checked on", "live files, then cut to", "the token budget"]),
    ]
    step, x0, cy = 226, 146, 108
    for i, (title, lines) in enumerate(stops):
        cx = x0 + i * step
        if i < len(stops) - 1:
            body.append(f'<path stroke="{c["line"]}" stroke-width="4" d="M{cx + 46} {cy}H{cx + step - 46}"/>')
            body.append(
                f'<path class="f" style="animation-delay:{i * 0.32:.2f}s" stroke="{c["red"]}" stroke-width="7" stroke-linecap="round" '
                f'pathLength="100" stroke-dasharray="18 200" stroke-dashoffset="20" d="M{cx + 46} {cy}H{cx + step - 46}"/>'
            )
        body.append(
            f'<g transform="translate({cx} {cy})"><circle class="b" style="animation-delay:{i * 0.32:.2f}s" r="44" fill="{c["red"]}"/>'
            f'<g fill="#fcfaf6" transform="scale(.56) translate(-50 -52)">{PAW}</g></g>'
        )
        body.append(t(title, cx, 196, 25, c["ink"], "bold", "middle"))
        for n, line in enumerate(lines):
            body.append(t(line, cx, 230 + n * 26, 18.5, c["soft"], "sans", "middle"))

    # What is on disk, under the index stop it belongs to.
    body.append(f'<rect x="40" y="334" width="1120" height="186" rx="8" fill="{c["surface"]}"/>')
    body.append(t("~/.cache/spoor/indexes/<hash>/", 72, 382, 23, c["ink"], "mono"))
    segments = [
        ("base.bgi", "trigram postings", "immutable, memory-mapped"),
        ("delta.bgi", "changed and deleted files", "compacts past 15% stale"),
        ("graph.bgi", "definitions, imports, calls", "every edge has a confidence"),
        ("graph_delta.bgi", "live graph overlay", "bound to the base header"),
    ]
    for i, (name, what, note) in enumerate(segments):
        x = 72 + i * 274
        body.append(t(name, x, 434, 23, c["red"], "mono"))
        body.append(t(what, x, 464, 19, c["ink"], "bold"))
        body.append(t(note, x, 491, 18, c["soft"]))
    style = (
        ".f{animation:f 2.6s cubic-bezier(.5,0,.4,1) 4}@keyframes f{0%{stroke-dashoffset:20}30%,100%{stroke-dashoffset:-104}}"
        ".b{animation:b 2.6s ease-out 4}@keyframes b{0%,20%{transform:scale(1)}5%{transform:scale(1.12)}}"
    )
    return svg(W, H, "spoor architecture: agent, CLI or MCP, global daemon, mmap index, verification and budget", style, body, c["ground"])


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    t = Type(Path(sys.argv[1]))
    for theme, c in THEMES.items():
        for name, draw in (
            ("hero", hero), ("benchmarks", bench), ("bench-projects", projects),
            ("bench-graph", graph), ("bench-tokens", tokens), ("architecture", architecture),
        ):
            path = OUT / f"{name}-{theme}.svg"
            art = draw(t, c)
            head, rest = art.split("\n", 1)
            path.write_text(f"{head}\n{t.take_defs()}{rest}")
            print(f"{path.name}: {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
