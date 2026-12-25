import {useId, useRef, useState, type CSSProperties} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import {useSeen} from '@site/src/lib/motion';
import {OutArrow, SpoorPaw} from './BloodPrimitives';
import {InkTabs} from './InkTabs';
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

/** A spoor-vs-tgrep measurement with the published ratio. */
type Versus = {ratio: string; spoor: string; tgrep: string};

type CorpusData = {
  id: CorpusKey;
  label: string;
  meta: string;
  rows: readonly BenchRow[];
  index: Versus;
  build: Versus;
};

// Exact measured numbers from website/docs/benchmarks.md (Linux x86-64, median of 7, warm cache, -l).
const CORPORA: readonly CorpusData[] = [
  {
    id: 'synthetic',
    label: 'Synthetic 51k',
    meta: '51,008 files, 168 MB',
    index: {ratio: '22.0×', spoor: '6.1 MB', tgrep: '133.9 MB'},
    build: {ratio: '6.4×', spoor: '935 ms', tgrep: '5,964 ms'},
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
    label: 'Django',
    meta: '7,109 files, 110 MB',
    index: {ratio: '6.0×', spoor: '7.2 MB', tgrep: '43.0 MB'},
    build: {ratio: '5.3×', spoor: '401 ms', tgrep: '2,131 ms'},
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
  return `${(rivalMs / spoorMs).toFixed(1)}×`;
}

const rivalTime = (row: BenchRow, rival: RivalKey): number =>
  rival === 'tgrep' ? row.tgrepMs : row.rgMs;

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
  const [lap, setLap] = useState(0);
  const cardRef = useRef<HTMLElement>(null);
  const seen = useSeen(cardRef);

  const corpus = CORPORA.find((c) => c.id === corpusId) ?? CORPORA[0]!;
  const rival = RIVALS.find((r) => r.id === rivalId) ?? RIVALS[0]!;
  const best = corpus.rows.reduce((a, b) =>
    rivalTime(b, rivalId) / b.spoorMs > rivalTime(a, rivalId) / a.spoorMs ? b : a,
  );

  return (
    <figure
      ref={cardRef}
      className={clsx(styles.card, className)}
      data-seen={seen ? '' : undefined}
      aria-label={`Search latency benchmark on ${corpus.label}, spoor daemon versus ${rival.col}`}>
      <div key={`${corpusId}-${rivalId}`} className={styles.figures}>
        <div className={styles.figure}>
          <span className={styles.big}>
            {formatSpeedup(rivalTime(best, rivalId), best.spoorMs)}
          </span>
          <span className={styles.bigLabel}>faster than {rival.col}</span>
          <span className={styles.bigNote}>
            best case, {best.query}: {formatMs(best.spoorMs)} vs{' '}
            {formatMs(rivalTime(best, rivalId))}
          </span>
        </div>
        <div className={styles.figure}>
          <span className={styles.big}>{corpus.index.ratio}</span>
          <span className={styles.bigLabel}>smaller index than tgrep</span>
          <span className={styles.bigNote}>
            {corpus.index.spoor} vs {corpus.index.tgrep}
          </span>
        </div>
        <div className={styles.figure}>
          <span className={styles.big}>{corpus.build.ratio}</span>
          <span className={styles.bigLabel}>faster cold build than tgrep</span>
          <span className={styles.bigNote}>
            {corpus.build.spoor} vs {corpus.build.tgrep}
          </span>
        </div>
      </div>

      <div className={styles.head}>
        <InkTabs
          tabs={CORPORA}
          active={corpusId}
          onChange={setCorpusId}
          label="Benchmark corpus"
          idBase={baseId}
        />
        <div className={styles.controls}>
          <div className={styles.rivalToggle} role="group" aria-label="Comparison baseline">
            {RIVALS.map((item) => (
              <button
                key={item.id}
                type="button"
                aria-pressed={item.id === rivalId}
                className={styles.rivalBtn}
                onClick={() => setRivalId(item.id)}>
                {item.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className={styles.again}
            onClick={() => setLap((n) => n + 1)}>
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path d="M13.2 8.2a5.2 5.2 0 1 1-1.6-3.9M11.9 1.6v3h-3" />
            </svg>
            Race again
          </button>
        </div>
      </div>

      <div
        role="tabpanel"
        id={`${baseId}-panel-${corpus.id}`}
        aria-labelledby={`${baseId}-tab-${corpus.id}`}
        className={styles.stage}>
        {/* Remounting restarts the race for a new corpus, rival or lap. */}
        <ul key={`${corpusId}-${rivalId}-${lap}`} className={styles.rows}>
          {corpus.rows.map((row) => {
            const rivalMs = rivalTime(row, rivalId);
            const share = Math.max(0.02, Math.min(1, row.spoorMs / rivalMs));
            const speedup = formatSpeedup(rivalMs, row.spoorMs);
            return (
              <li
                key={row.id}
                className={styles.row}
                style={{'--share': share.toFixed(4)} as CSSProperties}>
                <span className={styles.label}>
                  <span className={styles.labelName}>{row.label}</span>
                  <code className={styles.query}>{row.query}</code>
                </span>
                <span
                  className={styles.lane}
                  role="img"
                  aria-label={`spoor takes ${formatMs(row.spoorMs)} versus ${formatMs(rivalMs)} for ${rival.col}, ${speedup} faster`}>
                  <span className={styles.track}>
                    <span className={styles.wait} />
                    <span className={styles.fill} />
                  </span>
                  <span className={styles.runner}>
                    <SpoorPaw />
                  </span>
                </span>
                <span className={styles.gain}>{speedup}</span>
                <span className={styles.times}>
                  <b>{formatMs(row.spoorMs)}</b> vs {formatMs(rivalMs)}
                </span>
              </li>
            );
          })}
        </ul>
        <p className={styles.key}>
          <span className={styles.keyFill} aria-hidden="true" /> spoor, done
          <span className={styles.keyWait} aria-hidden="true" /> {rival.col},
          still searching
        </p>
      </div>

      <figcaption className={styles.foot}>
        <span>
          {corpus.meta}. Median of 7 runs, warm cache, <code>-l</code> mode.
          Daemon, disk
          and scan modes return identical matches.
        </span>
        {showDetailsLink ? (
          <Link className={styles.detailLink} to="/docs/benchmarks">
            Full results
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
