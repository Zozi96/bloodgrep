import {Fragment, useRef, type CSSProperties, type ReactNode} from 'react';
import races from '@generated/benchmarks/default/races.json';
import runs from '@generated/benchmarks/default/runs.json';
import {useSeen} from '@site/src/lib/motion';
import {
  OURS,
  decimals,
  formatNumber,
  formatWithUnit,
  unitOf,
  type Column,
  type LoadedRun,
  type Row,
  type Table,
  type Topic,
  type Unit,
} from '@site/src/lib/benchmarks';
import {BenchmarkChart} from './BenchmarkChart';
import styles from './BenchmarkResults.module.css';

/** The only markup the data may carry: `code` and [text](https://…). */
function Inline({text}: {text: string}): ReactNode {
  return text.split(/(`[^`]+`|\[[^\]]+\]\(https:[^)\s]+\))/).map((part, i) => {
    if (i % 2 === 0) return <Fragment key={i}>{part}</Fragment>;
    if (part.startsWith('`')) return <code key={i}>{part.slice(1, -1)}</code>;
    const [label, href] = part.slice(1, -1).split('](');
    return (
      <a key={i} href={href} target="_blank" rel="noopener noreferrer">
        {label}
      </a>
    );
  });
}

const UNIT_LABEL: Partial<Record<Unit, string>> = {
  ms: 'ms',
  tokens: 'tokens',
  percent: '%',
  kB: 'kB',
};

/** The unit to print beside a column heading, unless the heading says it already. */
const headingUnit = (c: Column) => {
  const unit = c.unit && UNIT_LABEL[c.unit];
  return unit && c.label.toLowerCase() !== unit ? unit : undefined;
};

const isNumber = (value: unknown): value is number => typeof value === 'number';

function BenchTable({table}: {table: Table}): ReactNode {
  const ref = useRef<HTMLTableElement>(null);
  const seen = useSeen(ref, 0);
  const {columns, rows, scale} = table;

  const shared = scale === 'row' && table.unit ? UNIT_LABEL[table.unit] : undefined;
  const hint = [
    shared,
    scale === 'row' && `${table.better ?? 'lower'} is better`,
  ].filter(Boolean);

  const inRow = (row: Row) => columns.map((c) => row.values[c.id]).filter(isNumber);
  const inColumn = (c: Column) => rows.map((row) => row.values[c.id]).filter(isNumber);
  // Numbers that sit under each other share their decimals, unless each row
  // has a unit of its own.
  const digitsOf = (row: Row, c: Column) =>
    row.unit ? decimals(inRow(row)) : decimals(inColumn(c));

  const cell = (row: Row, c: Column): ReactNode => {
    const value = row.values[c.id] ?? null;
    if (value === null || value === '') return <span className={styles.none}>–</span>;
    if (!isNumber(value)) return <Inline text={value} />;
    const unit = unitOf(table, row, c);
    // The unit is in the heading already, except where it changes by row.
    return row.unit
      ? formatWithUnit(value, unit, digitsOf(row, c))
      : formatNumber(value, unit, digitsOf(row, c));
  };

  const barOf = (row: Row, c: Column): number | undefined => {
    const value = row.values[c.id];
    if (!scale || !isNumber(value)) return undefined;
    const peers = scale === 'row' ? inRow(row) : inColumn(c);
    const top = Math.max(...peers);
    return peers.length > 1 && top > 0 ? value / top : undefined;
  };

  const winner = (row: Row): number | undefined => {
    const peers = inRow(row);
    if (scale !== 'row' || peers.length < 2) return undefined;
    return table.better === 'higher' ? Math.max(...peers) : Math.min(...peers);
  };

  const numeric = (c: Column) => rows.some((row) => isNumber(row.values[c.id]));
  const caveats = columns.filter((c) => c.note);

  return (
    <figure className={styles.table}>
      <figcaption className={styles.caption}>
        <b>{table.title}</b>
        {hint.length > 0 && <span>{hint.join(', ')}</span>}
      </figcaption>
      <div
        className={styles.scroll}
        tabIndex={0}
        role="region"
        aria-label={table.title}>
        <table ref={ref} className={styles.grid} data-seen={seen ? '' : undefined}>
          <thead>
            <tr>
              <td />
              {columns.map((c) => {
                const unit = headingUnit(c);
                return (
                  <th
                    key={c.id}
                    scope="col"
                    data-num={numeric(c) ? '' : undefined}
                    data-ours={c.tool === OURS ? '' : undefined}>
                    <Inline text={c.label} />
                    {unit && <small> {unit}</small>}
                    {c.note && <sup>*</sup>}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => {
              const best = winner(row);
              return (
                <tr key={`${row.label}-${i}`}>
                  <th scope="row">
                    <Inline text={row.label} />
                    {row.query && <code className={styles.query}>{row.query}</code>}
                    {row.files !== undefined && (
                      <small>{formatWithUnit(row.files, 'files')}</small>
                    )}
                    {row.note && (
                      <small>
                        <Inline text={row.note} />
                      </small>
                    )}
                  </th>
                  {columns.map((c) => {
                    const bar = barOf(row, c);
                    const value = row.values[c.id];
                    const unit = headingUnit(c);
                    return (
                      <td
                        key={c.id}
                        data-label={
                          c.label.replaceAll('`', '') + (unit ? `, ${unit}` : '')
                        }
                        data-num={numeric(c) ? '' : undefined}
                        data-ours={c.tool === OURS ? '' : undefined}
                        data-best={best !== undefined && value === best ? '' : undefined}>
                        <span className={styles.value}>{cell(row, c)}</span>
                        {bar !== undefined && (
                          <span
                            className={styles.bar}
                            aria-hidden="true"
                            style={{'--bar': bar.toFixed(4)} as CSSProperties}
                          />
                        )}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {(table.note || caveats.length > 0) && (
        <div className={styles.notes}>
          {table.note && (
            <p>
              <Inline text={table.note} />
            </p>
          )}
          {caveats.map((c) => (
            <p key={c.id}>
              * <Inline text={`${c.label}: ${c.note}`} />
            </p>
          ))}
        </div>
      )}
    </figure>
  );
}

const day = (date: string) =>
  new Date(`${date}T00:00:00Z`).toLocaleDateString('en-US', {
    dateStyle: 'medium',
    timeZone: 'UTC',
  });

function RunTables({run, topic}: {run: LoadedRun; topic: Topic}): ReactNode {
  return (
    <>
      <p className={styles.meta}>
        {day(run.date)}. {run.build}. {run.machine}. {run.method}{' '}
        {run.source && (
          <a
            href={`https://github.com/Zozi96/spoor/blob/main/BENCHMARKS.md#${run.source}`}
            target="_blank"
            rel="noopener noreferrer">
            Full write-up
          </a>
        )}
      </p>
      {run.tables
        .filter((table) => table.topic === topic)
        .map((table) => (
          <BenchTable key={table.id} table={table} />
        ))}
    </>
  );
}

/** Every table about one topic, newest run first. Older runs start folded. */
export function BenchmarkResults({topic}: {topic: Topic}): ReactNode {
  const about = runs.filter((run) => run.tables.some((t) => t.topic === topic));
  if (about.length === 1) return <RunTables run={about[0]!} topic={topic} />;
  return about.map((run, i) => (
    <details key={run.id} className={styles.run} open={i === 0}>
      <summary className={styles.summary}>
        <span>{run.title}</span>
        {run.upcoming && <span className={styles.next}>next release</span>}
      </summary>
      <RunTables run={run} topic={topic} />
    </details>
  ));
}

/** The race over every run that has rivals. */
export function BenchmarkRace(): ReactNode {
  return <BenchmarkChart runs={races} />;
}
