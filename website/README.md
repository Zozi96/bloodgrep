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
