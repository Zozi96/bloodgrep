#!/usr/bin/env python3
"""Generate the README artwork: hero, benchmarks and architecture, light and dark.

GitHub strips web fonts from SVG images, so all text is converted to outlines.

    npm i --prefix /tmp/fonts @fontsource/anton @fontsource/ibm-plex-sans @fontsource/ibm-plex-mono
    pip install fonttools
    python3 docs/assets/generate.py /tmp/fonts/node_modules/@fontsource

Benchmark numbers come from BENCHMARKS.md (synthetic 51k corpus, -l mode).
"""

import math
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parent

FONT_FILES = {
    "display": "anton/files/anton-latin-400-normal.woff",
    "sans": "ibm-plex-sans/files/ibm-plex-sans-latin-400-normal.woff",
    "bold": "ibm-plex-sans/files/ibm-plex-sans-latin-600-normal.woff",
    "mono": "ibm-plex-mono/files/ibm-plex-mono-latin-500-normal.woff",
}

THEMES = {
    "dark": dict(
        ground="#0a0a0a", surface="#161414", ink="#f4f2ee", soft="#a8a29a", line="#3a3433",
        grass="#5d5551", red="#dc1f3a", stamp="#e82843", on_stamp="#0a0a0a", wait="#4b4341",
    ),
    "light": dict(
        ground="#f5f2ec", surface="#e9e4da", ink="#111010", soft="#59534c", line="#bcb4a7",
        grass="#a89e90", red="#c81832", stamp="#c41630", on_stamp="#fcfaf6", wait="#b3aa9c",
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


QUERIES = [
    ("Needle", "ZQX_NEEDLE_SYMBOL", 4.6, 6.8, 313.9),
    ("Regex", "fn [a-z_]+_handler", 6.3, 39.7, 272.7),
    ("Ubiquitous", "compute_total", 118.1, 1752.4, 809.8),
    ("No literal", "[0-9]{4}", 115.0, 1755.7, 760.7),
    ("Fixed string", "// def fake(", 3.9, 12.0, 324.1),
]


def ms(v):
    return f"{v:,.1f} ms"


def bench(t, c):
    W, H = 1200, 736
    race = 2.2
    body = []
    figures = [("15.3×", "faster than tgrep-serve", "best case, 115.0 vs 1,755.7 ms", 56),
               ("22.0×", "smaller index than tgrep", "6.1 MB vs 133.9 MB", 446),
               ("6.4×", "faster cold build than tgrep", "935 ms vs 5,964 ms", 820)]
    for i, (big, label, note, x) in enumerate(figures):
        body.append(t(big, x, 142, 108, c["red"] if i == 0 else c["ink"], "display"))
        body.append(t(label, x, 184, 24, c["ink"], "bold"))
        body.append(t(note, x, 214, 20, c["soft"]))

    body.append(
        f'<pattern id="wait" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<rect width="3" height="9" fill="{c["wait"]}"/></pattern>'
    )
    x, w, y = 292, 580, 262
    for name, query, spoor, tgrep, _ in QUERIES:
        share = spoor / tgrep
        body.append(t(name, 56, y + 18, 23, c["ink"], "bold"))
        body.append(t(query, 56, y + 43, 18, c["soft"], "mono"))
        body.append(f'<rect x="{x}" y="{y}" width="{w}" height="38" rx="3" fill="{c["surface"]}"/>')
        body.append(
            f'<rect class="r" style="animation-duration:{race}s" x="{x}" y="{y}" width="{w}" height="38" rx="3" fill="url(#wait)"/>'
        )
        body.append(
            f'<rect class="r" style="animation-duration:{race * share:.2f}s" x="{x}" y="{y}" '
            f'width="{w * share:.1f}" height="38" rx="3" fill="{c["red"]}"/>'
        )
        body.append(
            f'<g transform="translate({x + w * share:.1f} {y + 19})"><g class="p" style="animation-delay:{race * share - 0.08:.2f}s">'
            f'<circle r="21" fill="{c["ground"]}"/><g fill="{c["red"]}" transform="rotate(90) scale(.31) translate(-50 -52)">{PAW}</g></g></g>'
        )
        body.append(t(f"{tgrep / spoor:.1f}×", 976, y + 33, 36, c["ink"], "display", "end"))
        body.append(t(ms(spoor), 1000, y + 16, 20, c["ink"], "bold"))
        body.append(t("vs " + ms(tgrep), 1000, y + 41, 20, c["soft"]))
        y += 78

    y += 12
    body.append(f'<rect x="56" y="{y - 14}" width="34" height="16" rx="2" fill="{c["red"]}"/>')
    body.append(t("spoor, done", 100, y, 20, c["soft"]))
    body.append(f'<rect x="244" y="{y - 14}" width="34" height="16" rx="2" fill="{c["surface"]}"/><rect x="244" y="{y - 14}" width="34" height="16" rx="2" fill="url(#wait)"/>')
    body.append(t("tgrep-serve, still searching", 288, y, 20, c["soft"]))
    body.append(t("51,008 files, 168 MB. Median of 7 runs, warm cache, -l mode, spoor 0.1.2 on Linux x86-64.", 56, y + 40, 18, c["soft"]))
    style = (
        ".r{transform-box:fill-box;transform-origin:0 50%;animation:r linear backwards}@keyframes r{from{transform:scaleX(0)}}"
        ".p{transform-box:fill-box;transform-origin:center;animation:p .3s cubic-bezier(.2,1.4,.4,1) backwards}"
        "@keyframes p{from{opacity:0;transform:scale(2)}}"
    )
    return svg(W, H, "spoor is 1.5 to 15.3 times faster than tgrep-serve, with a 22 times smaller index", style, body, c["ground"])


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
        for name, draw in (("hero", hero), ("benchmarks", bench), ("architecture", architecture)):
            path = OUT / f"{name}-{theme}.svg"
            art = draw(t, c)
            head, rest = art.split("\n", 1)
            path.write_text(f"{head}\n{t.take_defs()}{rest}")
            print(f"{path.name}: {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
