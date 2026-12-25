# Benchmark data

Every `.json` file here is one benchmark run. The docs site draws all of them:
the race on the home page and every table on the Benchmarks page. **Adding a
file publishes the run; no page needs an edit.** A malformed file stops the
build and says what to fix.

## Add a run

```sh
python3 bench/bench_popular.py popular.json                 # spoor against other tools
python3 bench/bench_v03.py ./spoor --json axes.json         # graph, edits and agent tasks
python3 bench/publish.py popular.json axes.json --title "spoor 0.4.0 on a laptop"
cd website && npm run build                                 # checks the file
```

`publish.py` takes one raw file or both. For results from anywhere else, write
the file by hand: start from the smallest table below and add what you have.

## What the site does by itself

- **Order:** newest first, by file name (`YYYY-MM-DD-NN-topic.json`). The newest
  run of each topic starts open and the others start folded.
- **Home page:** it leads with the newest run whose `release` can be installed,
  that is, one no later than the version in `website/package.json`. Later ones
  are marked "next release" until that version ships.
- **Race:** any table with `"race": true` becomes a tab, and every tool in it a
  rival. It opens on the fastest rival.
- **Ratios, bars and the bold best value** are worked out from the numbers.
  Never write a ratio in the data.

## Format

```json
{
  "schema": "spoor.bench/v1",
  "title": "spoor 0.4.0 on a laptop",
  "date": "2027-01-15",
  "release": "0.4.0",
  "build": "spoor 0.4.0, Blood 0.0.22",
  "machine": "AMD EPYC, 4 vCPUs, 7.8 GiB RAM, Linux x86-64",
  "method": "Median of 7 runs, warm cache. ripgrep 14.1.0.",
  "corpora": {
    "rails": {"label": "Rails", "detail": "5,083 files, 43 MB"}
  },
  "tables": [
    {
      "id": "search-rails",
      "topic": "search",
      "title": "Rails, search time",
      "corpus": "rails",
      "unit": "ms",
      "scale": "row",
      "race": true,
      "columns": [
        {"id": "spoor", "label": "spoor", "tool": "spoor"},
        {"id": "rg", "label": "ripgrep", "tool": "ripgrep"}
      ],
      "rows": [
        {"label": "Q1 needle", "query": "class Engine", "files": 2, "values": {"spoor": 2.6, "rg": 80.1}}
      ]
    }
  ]
}
```

**Run**

| Field | Meaning |
|---|---|
| `release` | First spoor release that contains the measured code, `X.Y.Z` |
| `source` | Optional heading anchor in `BENCHMARKS.md` with the write-up |
| `corpora` | The corpora that tables refer to |

**Table**

| Field | Meaning |
|---|---|
| `topic` | Section of the page: `search`, `index`, `languages`, `graph`, `agents` or `versions` |
| `scale` | What the bars compare: `row` for tools side by side, `column` for one tool across projects. Leave it out for no bars |
| `better` | `lower` (default) or `higher` |
| `race` | Offer the table in the race. It needs a `corpus`, the unit `ms`, a spoor column and a rival |
| `unit` | `ms`, `bytes`, `tokens`, `percent`, `files`, `count` or `kB`. A column or a row can set its own |
| `note` | Shown under the table. Columns and rows can have one too |

**Values** are numbers, text such as `"did not finish"`, or `null` for not
measured. Text and notes can use `` `code` `` and `[links](https://…)`. Mark
spoor's own columns with `"tool": "spoor"`.

For the race to compare index costs too, add a table with the topic `index` and
the same `corpus`, with rows whose `id` is `index_size` (in `bytes`) and
`cold_build` (in `ms`).
