# spoor — brand asset set (DESIGN NOTE)

Generated 2026-12-24 in `~/workspace/spoor-assets-work/`. Nothing in
`~/workspace/bloodgrep` or `~/workspace/spoor` was touched.

## Who wrote what

- **agy (Antigravity CLI, `--model gemini-pro-orchestrator-neon` — house pairing:
  planner Gemini 4 Neon High, executor Gemini 4 Hydrogen High)** designed and
  wrote all three SVGs in one headless run. First attempt was auto-denied by
  headless permission mode (no output); the retry with
  `--dangerously-skip-permissions` succeeded and the SVGs were valid on the
  first delivery — no fix-up iteration was needed.
- **Bulma (this agent)** verified the palette against the old bloodgrep assets
  (read-only), validated the SVGs, rendered the PNGs with cairosvg 2.9.1
  (installed in the local `.venv/` — no rsvg-convert/convert/inkscape exists on
  this VM), verified dimensions/pixels, and wrote this note. No SVG content
  was hand-edited by Bulma.

## What agy proposed (its design, as delivered)

- **Canonical paw mark** on a 0–100 grid, shared by all three files: four
  elliptical toe pads in an arc (rotations −26°, −10°, +10°, +26°; inner toes
  slightly larger) over a central metacarpal pad drawn as a symmetric
  cubic-Bézier "shield" with a subtle bottom arch. All in brand red `#dc1f3a`.
- **spoor.svg** (640×160, transparent): mark at left, lowercase bold
  sans-serif `<text>` "spoor" in `#f5f5f5`, font-size 122, letter-spacing −2.
- **spoor-icon.svg** (1024×1024): `#0e0e0e` rounded square (rx=224) filling the
  canvas — same geometry as the old bloodgrep icon — paw scaled to ~66.6% of
  canvas width, centered.
- **social-card.svg** (1280×640): dark canvas, subtle red radial glow behind
  the hero lockup, 1.5px `#1e1e1e` inset border; below the wordmark an amber
  `#d97706` dot + short red divider, tagline "Indexed code search for agents"
  in `#a3a3a3`; on the right, a trail of four progressively smaller/fainter
  paw prints (opacity 0.22 → 0.05) in alternating stride, going up-right —
  the "spoor" (animal track) motif.

## Palette (verified against the previous brand)

Read from `~/workspace/bloodgrep/docs/assets/bloodgrep-icon.svg` (read-only):
background `#0e0e0e`, red `#dc1f3a`. The task brief's "#0b0e14 approx" for the
background was superseded by the actual file value `#0e0e0e` for continuity.
Amber `#d97706` kept as the sparse secondary accent. Extra neutrals introduced
by agy: `#f5f5f5` (wordmark text), `#a3a3a3` (tagline), `#1e1e1e`/`#262626`
(border/divider grays).

## Verification (measured, 2026-12-24)

| File | Check | Result |
|---|---|---|
| spoor.svg | XML parse (xml.etree) | OK — svg 640×160, viewBox `0 0 640 160`, 999 bytes |
| spoor-icon.svg | XML parse | OK — 1024×1024, viewBox `0 0 1024 1024`, 942 bytes |
| social-card.svg | XML parse | OK — 1280×640, viewBox `0 0 1280 640`, 4,446 bytes |
| all SVGs | `<image>` tags / external refs | none (grep exit 1); only the SVG xmlns URI |
| spoor-icon-512.png | PIL size | 512×512 RGBA, 18,712 bytes; center pixel = (220,31,58) = `#dc1f3a` |
| spoor-icon-1024.png | PIL size | 1024×1024 RGBA, 40,482 bytes; center pixel = `#dc1f3a` |
| social-card.png | PIL size | 1280×640 RGB, 58,006 bytes; corner pixel = (14,14,14) = `#0e0e0e` |

Visual check of the rendered PNGs: paw reads clearly as a paw print, wordmark
and tagline render in generic sans-serif, amber dot and fading trail present.

## Deviations / notes

- Background is `#0e0e0e` (actual old-brand value), not the brief's
  approximate `#0b0e14`.
- Wordmark text is a live SVG `<text>` element with generic `sans-serif`
  (per spec), so its exact glyph shapes depend on the viewer's font stack;
  if a fixed outline wordmark is ever needed, convert text to paths in a
  follow-up pass.
- The `.venv/` directory in this folder is just the cairosvg renderer
  environment; it is not part of the brand set.
