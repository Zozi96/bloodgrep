import {useId, useRef, useState, type KeyboardEvent} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import {OutArrow} from './BloodPrimitives';
import styles from './BenchmarkChart.module.css';

type CorpusKey = 'synthetic' | 'django';
type RivalKey = 'tgrep' | 'rg';

type BenchRow = {
  id: string;
  label: string;
  query: string;
  spoorMs: number;
  tgrepMs: number;
  rgMs: number;
};

type CorpusData = {
  id: CorpusKey;
  tabLabel: string;
  meta: string;
  rows: readonly BenchRow[];
  indexStat: string;
  buildStat: string;
  parityStat: string;
};

// Exact measured numbers from website/docs/benchmarks.md (Linux x86-64, median of 7, warm cache, -l).
const CORPORA: readonly CorpusData[] = [
  {
    id: 'synthetic',
    tabLabel: 'synthetic-51k',
    meta: '51,008 files · 168 MB',
    indexStat: 'Index: 6.1 MB vs 133.9 MB (22.0× smaller)',
    buildStat: 'Cold build: 935 ms vs 5,964 ms (6.4× faster)',
    parityStat: 'Exact 3-way parity',
    rows: [
      {
        id: 'q1',
        label: 'Q1 needle',
        query: 'ZQX_NEEDLE_SYMBOL',
        spoorMs: 4.6,
        tgrepMs: 6.8,
        rgMs: 313.9,
      },
      {
        id: 'q2',
        label: 'Q2 regex',
        query: 'fn [a-z_]+_handler',
        spoorMs: 6.3,
        tgrepMs: 39.7,
        rgMs: 272.7,
      },
      {
        id: 'q3',
        label: 'Q3 ubiquitous',
        query: 'compute_total',
        spoorMs: 118.1,
        tgrepMs: 1752.4,
        rgMs: 809.8,
      },
      {
        id: 'q4',
        label: 'Q4 no literal',
        query: '[0-9]{4}',
        spoorMs: 115.0,
        tgrepMs: 1755.7,
        rgMs: 760.7,
      },
      {
        id: 'q5',
        label: 'Q5 fixed',
        query: '// def fake(',
        spoorMs: 3.9,
        tgrepMs: 12.0,
        rgMs: 324.1,
      },
    ],
  },
  {
    id: 'django',
    tabLabel: 'Django',
    meta: '7,109 files · 110 MB',
    indexStat: 'Index: 7.2 MB vs 43.0 MB (6.0× smaller)',
    buildStat: 'Cold build: 401 ms vs 2,131 ms (5.3× faster)',
    parityStat: 'Exact 3-way parity',
    rows: [
      {
        id: 'q1',
        label: 'Q1 needle',
        query: 'class QuerySet',
        spoorMs: 4.6,
        tgrepMs: 7.7,
        rgMs: 94.4,
      },
      {
        id: 'q2',
        label: 'Q2 regex',
        query: 'def [a-z_]+_handler',
        spoorMs: 5.9,
        tgrepMs: 10.0,
        rgMs: 87.1,
      },
      {
        id: 'q3',
        label: 'Q3 broad',
        query: 'from django',
        spoorMs: 10.7,
        tgrepMs: 72.5,
        rgMs: 117.3,
      },
      {
        id: 'q4',
        label: 'Q4 no literal',
        query: '[0-9]{4}',
        spoorMs: 14.3,
        tgrepMs: 98.1,
        rgMs: 124.9,
      },
      {
        id: 'q5',
        label: 'Q5 fixed',
        query: 'def get',
        spoorMs: 6.1,
        tgrepMs: 21.1,
        rgMs: 124.2,
      },
    ],
  },
];

const RIVALS: readonly {id: RivalKey; label: string; col: string}[] = [
  {id: 'tgrep', label: 'vs tgrep-serve', col: 'tgrep-serve'},
  {id: 'rg', label: 'vs ripgrep', col: 'rg 14.1.0'},
];

function formatMs(ms: number): string {
  return ms >= 1000
    ? `${ms.toLocaleString('en-US', {minimumFractionDigits: 1, maximumFractionDigits: 1})} ms`
    : `${ms.toFixed(1)} ms`;
}

function formatSpeedup(rivalMs: number, spoorMs: number): string {
  const ratio = rivalMs / spoorMs;
  const digits = ratio >= 10 ? 1 : 1;
  return `${ratio.toFixed(digits)}× faster`;
}

export function BenchmarkChart({
  showDetailsLink = false,
  className,
}: {
  showDetailsLink?: boolean;
  className?: string;
}) {
  const baseId = useId();
  const [corpusId, setCorpusId] = useState<CorpusKey>('synthetic');
  const [rivalId, setRivalId] = useState<RivalKey>('tgrep');
  const corpusRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const corpus = CORPORA.find((c) => c.id === corpusId) ?? CORPORA[0]!;
  const rival = RIVALS.find((r) => r.id === rivalId) ?? RIVALS[0]!;

  const handleCorpusKey = (e: KeyboardEvent<HTMLButtonElement>, idx: number) => {
    const count = CORPORA.length;
    let next = -1;
    if (e.key === 'ArrowRight') next = (idx + 1) % count;
    else if (e.key === 'ArrowLeft') next = (idx - 1 + count) % count;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = count - 1;
    if (next < 0) return;
    e.preventDefault();
    const target = CORPORA[next];
    if (!target) return;
    setCorpusId(target.id);
    corpusRefs.current[next]?.focus();
  };

  return (
    <figure
      className={clsx(styles.card, className)}
      aria-label={`Search latency benchmark on ${corpus.tabLabel}, spoor daemon versus ${rival.col}`}>
      <div className={styles.head}>
        <div
          className={styles.corpusTabs}
          role="tablist"
          aria-label="Benchmark corpus">
          {CORPORA.map((item, idx) => {
            const selected = item.id === corpusId;
            return (
              <button
                key={item.id}
                ref={(el) => {
                  corpusRefs.current[idx] = el;
                }}
                type="button"
                role="tab"
                id={`${baseId}-corpus-${item.id}`}
                aria-selected={selected}
                tabIndex={selected ? 0 : -1}
                className={styles.tab}
                onClick={() => setCorpusId(item.id)}
                onKeyDown={(e) => handleCorpusKey(e, idx)}>
                {item.tabLabel}
              </button>
            );
          })}
        </div>

        <div className={styles.rivalToggle} role="group" aria-label="Comparison baseline">
          {RIVALS.map((item) => {
            const active = item.id === rivalId;
            return (
              <button
                key={item.id}
                type="button"
                aria-pressed={active}
                className={clsx(styles.rivalBtn, active && styles.rivalActive)}
                onClick={() => setRivalId(item.id)}>
                {item.label}
              </button>
            );
          })}
        </div>
      </div>

      <div
        role="tabpanel"
        id={`${baseId}-panel-${corpus.id}`}
        aria-labelledby={`${baseId}-corpus-${corpus.id}`}
        tabIndex={0}
        className={styles.stage}>
        <div className={styles.colHead} aria-hidden="true">
          <span>query</span>
          <span className={styles.barHead}>
            <span className={styles.barHeadBlood}>spoor daemon</span>
            <span>{rival.col} (100%)</span>
          </span>
          <span className={styles.right}>speedup</span>
          <span className={clsx(styles.right, styles.msCol)}>spoor</span>
          <span className={clsx(styles.right, styles.msCol)}>{rivalId === 'tgrep' ? 'tgrep' : 'rg'}</span>
        </div>

        <ul className={styles.rows}>
          {corpus.rows.map((row) => {
            const rivalMs = rivalId === 'tgrep' ? row.tgrepMs : row.rgMs;
            const pct = Math.max(2, Math.min(100, (row.spoorMs / rivalMs) * 100));
            return (
              <li key={row.id} className={styles.row}>
                <span className={styles.label}>
                  <span className={styles.labelName}>{row.label}</span>
                  <code className={styles.query}>{row.query}</code>
                </span>
                <span
                  className={styles.track}
                  role="img"
                  aria-label={`spoor takes ${formatMs(row.spoorMs)} versus ${formatMs(rivalMs)} for ${rival.col}, ${formatSpeedup(rivalMs, row.spoorMs)}`}>
                  <span
                    className={styles.fill}
                    style={{width: `${pct.toFixed(2)}%`}}
                  />
                  <span className={styles.void} />
                </span>
                <span className={clsx(styles.right, styles.gain)}>
                  {formatSpeedup(rivalMs, row.spoorMs)}
                </span>
                <span className={clsx(styles.right, styles.spoorVal, styles.msCol)}>
                  {formatMs(row.spoorMs)}
                </span>
                <span className={clsx(styles.right, styles.rivalVal, styles.msCol)}>
                  {formatMs(rivalMs)}
                </span>
              </li>
            );
          })}
        </ul>
      </div>

      <figcaption className={styles.foot}>
        <div className={styles.footStats}>
          <span>{corpus.meta}</span>
          <span className={styles.sep} aria-hidden="true">·</span>
          <span>{corpus.indexStat}</span>
          <span className={styles.sep} aria-hidden="true">·</span>
          <span>{corpus.buildStat}</span>
          <span className={styles.sep} aria-hidden="true">·</span>
          <span>{corpus.parityStat}</span>
        </div>
        {showDetailsLink ? (
          <Link className={styles.detailLink} to="/docs/benchmarks">
            Full results <span aria-hidden="true">→</span>
          </Link>
        ) : (
          <a
            className={styles.detailLink}
            href="https://github.com/Zozi96/spoor/blob/main/BENCHMARKS.md"
            target="_blank"
            rel="noopener noreferrer">
            BENCHMARKS.md <OutArrow />
          </a>
        )}
      </figcaption>
    </figure>
  );
}

export default BenchmarkChart;
