# spoor documentation site

Docusaurus site for [spoor](https://github.com/Zozi96/spoor), published
to GitHub Pages at https://zozi96.github.io/spoor/ by
`.github/workflows/deploy-docs.yml` on every push to `main` that touches
`website/`.

```sh
npm install
npm start        # local dev server
npm run build    # production build into build/
```

The Benchmarks page and the race on the home page are drawn from the files in
[`data/benchmarks/`](data/benchmarks/README.md). To publish a run, add a file
there with `bench/publish.py`; no page needs an edit.

## Drawings and sounds

The figures that answer the visitor (`src/components/*Lab.tsx` and
`GroundPrint.tsx`) work in the page: `src/lib/tinyIndex.ts` is a small trigram
index over made-up files, and `src/lib/budget.ts` follows
`src/budget/budget.blood`, so change both together.

The sounds in `src/lib/sound.ts` are synthesised when they are played; there
are no audio files. They answer something the visitor did, never a scroll or a
page load, and the button in the navbar turns them off for good. Visitors who
ask for reduced motion start with them off.

`src/css/dither.png`, the grain of the red bars, is written by
`node scripts/make-dither.mjs`.
