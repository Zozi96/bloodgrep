import {
  useEffect,
  useId,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import {useSeen} from '@site/src/lib/motion';
import {play, playAll, type Cue} from '@site/src/lib/sound';
import {
  OURS,
  decimals,
  formatNumber,
  formatRatio,
  formatWithUnit,
  median,
  type Column,
  type LoadedRun,
  type Table,
} from '@site/src/lib/benchmarks';
import {OutArrow, SpoorPaw} from './BloodPrimitives';
import {InkTabs} from './InkTabs';
import {Rolling} from './Rolling';
import styles from './BenchmarkChart.module.css';

/** Seconds the longest bar takes. The stylesheet runs the race at this pace. */
const RACE_S = 1.9;

type Lap = {
  label: string;
  query?: string;
  ours: number;
  theirs: number;
};

/** Rows that both sides finished with a time. */
function lapsOf(table: Table, ours: Column, rival: Column): Lap[] {
  return table.rows.flatMap((row) => {
    const a = row.values[ours.id];
    const b = row.values[rival.id];
    return typeof a === 'number' && typeof b === 'number'
      ? [{label: row.label, query: row.query, ours: a, theirs: b}]
      : [];
  });
}

/** Share of the longer of the two times that spoor took. */
const shareOf = ({ours, theirs}: Lap) => Math.max(0.004, ours / Math.max(ours, theirs));

/** A paw comes down as each red bar stops, quickest first. */
const finishCues = (laps: Lap[]): Cue[] =>
  laps.map((lap, i) => ({
    sound: 'step',
    at: shareOf(lap) * RACE_S,
    pan: shareOf(lap) - 0.5,
    // Bars that stop together would only be louder, not more.
    gain: laps.slice(0, i).some((l) => Math.abs(shareOf(l) - shareOf(lap)) < 0.02) ? 0.3 : 0.9,
  }));

const digitsOf = (laps: Lap[]): number =>
  decimals(laps.flatMap((lap) => [lap.ours, lap.theirs]));

const rivalsOf = (table: Table, ours: Column): Column[] =>
  table.columns.filter(
    (column) =>
      column.tool && column.tool !== OURS && lapsOf(table, ours, column).length > 0,
  );

const oursOf = (table: Table): Column =>
  table.columns.find((column) => column.tool === OURS)!;

/** The rival that is hardest to beat, so the default view flatters nobody. */
function fastestRival(table: Table): Column {
  const ours = oursOf(table);
  const typical = (rival: Column) =>
    median(lapsOf(table, ours, rival).map((lap) => lap.theirs));
  return rivalsOf(table, ours).reduce((a, b) => (typical(b) < typical(a) ? b : a));
}

function indexCost(run: LoadedRun, corpus: string | undefined, id: string, tool?: string) {
  const table = run.tables.find((t) => t.topic === 'index' && t.corpus === corpus);
  const column = table?.columns.find((c) => c.tool === tool);
  const value = column && table?.rows.find((row) => row.id === id)?.values[column.id];
  return typeof value === 'number' ? value : undefined;
}

function Figure({big, label, note}: {big: string; label: string; note: ReactNode}) {
  // "12.4 MB": the unit goes small, so the figure stays on one line.
  const [value, unit] = big.split(' ');
  return (
    <div className={styles.figure}>
      <span className={styles.big}>
        <Rolling text={value!} />
        {unit && <small> {unit}</small>}
      </span>
      <span className={styles.bigLabel}>{label}</span>
      <span className={styles.bigNote}>{note}</span>
    </div>
  );
}

/** How two costs compare, whoever wins. */
function versus(ours: number, theirs: number, better: string, worse: string) {
  return ours <= theirs
    ? {big: formatRatio(theirs / ours), word: better}
    : {big: formatRatio(ours / theirs), word: worse};
}

function Figures({
  run,
  table,
  rival,
  laps,
}: {
  run: LoadedRun;
  table: Table;
  rival: Column;
  laps: Lap[];
}): ReactNode {
  const gain = (lap: Lap) => lap.theirs / lap.ours;
  const digits = digitsOf(laps);
  const best = laps.reduce((a, b) => (gain(b) > gain(a) ? b : a));
  const worst = laps.reduce((a, b) => (gain(b) < gain(a) ? b : a));
  const lapNote = (lead: string, lap: Lap) => (
    <>
      {lead}, {lap.query ?? lap.label}: {formatNumber(lap.ours, 'ms', digits)} ms vs{' '}
      {formatNumber(lap.theirs, 'ms', digits)} ms
    </>
  );
  const top = versus(best.ours, best.theirs, 'faster', 'slower');
  const low = versus(worst.ours, worst.theirs, 'faster', 'slower');

  const size = indexCost(run, table.corpus, 'index_size', OURS);
  const rivalSize = indexCost(run, table.corpus, 'index_size', rival.tool);
  const build = indexCost(run, table.corpus, 'cold_build', OURS);
  const rivalBuild = indexCost(run, table.corpus, 'cold_build', rival.tool);

  const cost = [];
  if (size && rivalSize) {
    const {big, word} = versus(size, rivalSize, 'smaller', 'larger');
    cost.push(
      <Figure
        key="size"
        big={big}
        label={`${word} index than ${rival.tool}`}
        note={`${formatNumber(size, 'bytes')} vs ${formatNumber(rivalSize, 'bytes')}`}
      />,
    );
  }
  if (build && rivalBuild) {
    const {big, word} = versus(build, rivalBuild, 'faster', 'slower');
    cost.push(
      <Figure
        key="build"
        big={big}
        label={`${word} cold build than ${rival.tool}`}
        note={`${formatNumber(build)} ms vs ${formatNumber(rivalBuild)} ms`}
      />,
    );
  }

  return (
    <div className={styles.figures}>
      <Figure
        big={top.big}
        label={`${top.word} than ${rival.label}`}
        note={lapNote('best case', best)}
      />
      {cost.length > 0 ? (
        cost
      ) : (
        <>
          <Figure
            big={low.big}
            label={`${low.word} at the closest`}
            note={lapNote('tightest race', worst)}
          />
          {size && (
            <Figure
              big={formatNumber(size, 'bytes')}
              label="of index to keep"
              note={
                build
                  ? `built in ${formatNumber(build)} ms; ${rival.label} keeps none`
                  : `${rival.label} keeps none`
              }
            />
          )}
        </>
      )}
    </div>
  );
}

export function BenchmarkChart({
  runs,
  showDetailsLink = false,
  className,
}: {
  /** Runs with race tables, the one to lead with first. */
  runs: readonly LoadedRun[];
  showDetailsLink?: boolean;
  className?: string;
}): ReactNode {
  const baseId = useId();
  const [runId, setRunId] = useState(runs[0]?.id);
  const [corpusId, setCorpusId] = useState<string>();
  const [rivalId, setRivalId] = useState<string>();
  const [lap, setLap] = useState(0);
  const cardRef = useRef<HTMLElement>(null);
  const seen = useSeen(cardRef, 0.15);
  const hush = useRef<() => void>(() => undefined);
  useEffect(() => () => hush.current(), []);

  const run = runs.find((r) => r.id === runId) ?? runs[0];
  if (!run) return null;
  const tables = run.tables.filter((t) => t.race);
  const table = tables.find((t) => t.corpus === corpusId) ?? tables[0]!;
  const corpus = run.corpora[table.corpus!]!;
  const ours = oursOf(table);
  const rivals = rivalsOf(table, ours);
  const rival = rivals.find((r) => r.id === rivalId) ?? fastestRival(table);
  const laps = lapsOf(table, ours, rival);
  const digits = digitsOf(laps);
  const scene = `${run.id}/${table.id}/${rival.id}`;

  const race = (next: Lap[]) => {
    hush.current();
    hush.current = playAll(finishCues(next));
  };
  const raceIn = (t: Table, rivalOf: (t: Table) => Column) =>
    race(lapsOf(t, oursOf(t), rivalOf(t)));
  const keepRival = (t: Table) =>
    rivalsOf(t, oursOf(t)).find((r) => r.id === rivalId) ?? fastestRival(t);

  return (
    <figure
      ref={cardRef}
      className={clsx(styles.card, className)}
      data-seen={seen ? '' : undefined}
      style={{'--race': `${RACE_S}s`} as CSSProperties}
      aria-label={`Search latency on ${corpus.label}, spoor versus ${rival.label}`}>
      {runs.length > 1 && (
        <div className={styles.runs} role="group" aria-label="Benchmark run">
          {runs.map((r) => (
            <button
              key={r.id}
              type="button"
              aria-pressed={r.id === run.id}
              className={styles.runBtn}
              onClick={() => {
                play('twig');
                setRunId(r.id);
              }}>
              <span>{r.title}</span>
              {r.upcoming && <span className={styles.next}>next release</span>}
            </button>
          ))}
        </div>
      )}

      <Figures run={run} table={table} rival={rival} laps={laps} />

      <div className={styles.head}>
        <InkTabs
          tabs={tables.map((t) => ({
            id: t.corpus!,
            label: run.corpora[t.corpus!]!.label,
          }))}
          active={table.corpus!}
          onChange={(id) => {
            const next = tables.find((t) => t.corpus === id);
            if (next) raceIn(next, keepRival);
            setCorpusId(id);
          }}
          label="Benchmark corpus"
          idBase={baseId}
        />
        <button
          type="button"
          className={styles.again}
          onClick={() => {
            race(laps);
            setLap((n) => n + 1);
          }}>
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="M13.2 8.2a5.2 5.2 0 1 1-1.6-3.9M11.9 1.6v3h-3" />
          </svg>
          Race again
        </button>
      </div>

      <div
        role="tabpanel"
        id={`${baseId}-panel-${table.corpus}`}
        aria-labelledby={`${baseId}-tab-${table.corpus}`}
        className={styles.stage}>
        <div className={styles.rivals} role="group" aria-label="Race against">
          <span className={styles.rivalsLabel} aria-hidden="true">
            Against
          </span>
          {rivals.map((r) => (
            <button
              key={r.id}
              type="button"
              aria-pressed={r.id === rival.id}
              className={styles.rivalBtn}
              onClick={() => {
                play('twig', {level: rivals.indexOf(r) / rivals.length});
                raceIn(table, () => r);
                setRivalId(r.id);
              }}>
              {r.label}
            </button>
          ))}
        </div>

        <ul className={styles.rows}>
          {laps.map((row, i) => {
            const longest = Math.max(row.ours, row.theirs);
            const share = shareOf(row);
            const {big, word} = versus(row.ours, row.theirs, 'faster', 'slower');
            return (
              <li
                key={i}
                className={styles.row}
                style={
                  {
                    '--share': share.toFixed(4),
                    '--rival': (row.theirs / longest).toFixed(4),
                  } as CSSProperties
                }>
                <span className={styles.label}>
                  <span className={styles.labelName}>{row.label}</span>
                  {row.query && <code className={styles.query}>{row.query}</code>}
                </span>
                {/* A new lane starts the race over; the numbers roll on. */}
                <span
                  key={`${scene}/${lap}`}
                  className={styles.lane}
                  role="img"
                  aria-label={`spoor takes ${formatWithUnit(row.ours, 'ms')}, ${rival.label} ${formatWithUnit(row.theirs, 'ms')}: ${big} ${word}`}>
                  <span className={styles.track}>
                    <span className={styles.wait} />
                    <span className={styles.fill} />
                  </span>
                  <span className={styles.runner}>
                    <SpoorPaw />
                  </span>
                </span>
                <span className={styles.gain}>
                  <Rolling text={big} />
                  {word === 'slower' && <small>slower</small>}
                </span>
                <span className={styles.times}>
                  <b>
                    <Rolling text={formatWithUnit(row.ours, 'ms', digits)} />
                  </b>{' '}
                  vs <Rolling text={formatWithUnit(row.theirs, 'ms', digits)} />
                </span>
              </li>
            );
          })}
        </ul>
        <p className={styles.key}>
          <span>
            <i className={styles.keyFill} aria-hidden="true" /> spoor, done
          </span>{' '}
          <span>
            <i className={styles.keyWait} aria-hidden="true" /> {rival.label}, still
            searching
          </span>
        </p>
        {rival.note && (
          <p className={styles.caveat}>
            {rival.label}: {rival.note}
          </p>
        )}
      </div>

      <figcaption className={styles.foot}>
        <span>
          {corpus.label}: {corpus.detail}. {run.build}. {run.method}
        </span>
        {showDetailsLink && (
          <Link className={styles.detailLink} to="/docs/benchmarks">
            Every result
          </Link>
        )}
        {!showDetailsLink && run.source && (
          <a
            className={styles.detailLink}
            href={`https://github.com/Zozi96/spoor/blob/main/BENCHMARKS.md#${run.source}`}
            target="_blank"
            rel="noopener noreferrer">
            Method<OutArrow />
          </a>
        )}
      </figcaption>
    </figure>
  );
}
