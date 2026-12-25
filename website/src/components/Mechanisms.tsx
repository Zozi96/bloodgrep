import {useRef, type CSSProperties, type ReactNode} from 'react';
import clsx from 'clsx';
import {useSeen} from '@site/src/lib/motion';
import {PawShapes} from './BloodPrimitives';
import styles from './Mechanisms.module.css';

const QUERY = 'refund_handler';
const TRIGRAMS = Array.from({length: QUERY.length - 2}, (_, i) =>
  QUERY.slice(i, i + 3),
);

const MCP_TOOLS = [
  'search_code',
  'find_symbol',
  'find_references',
  'explore',
  'index_repo',
  'index_status',
  'drop_index',
] as const;

const index = (i: number) => ({'--i': i}) as CSSProperties;

function TrigramFigure(): ReactNode {
  return (
    <div className={styles.trigrams} aria-hidden="true">
      <div className={styles.word}>
        {QUERY}
        <span className={styles.window} />
      </div>
      <div className={styles.grams}>
        {TRIGRAMS.map((gram, i) => (
          <span key={gram} style={index(i)}>
            {gram}
          </span>
        ))}
      </div>
    </div>
  );
}

function DaemonFigure(): ReactNode {
  const lines = ['M96 30H150Q170 30 178 52L186 74', 'M96 90H180', 'M96 150H150Q170 150 178 128L186 106'];
  return (
    <svg className={styles.daemon} viewBox="0 0 330 180" aria-hidden="true">
      {lines.map((d, i) => (
        <g key={d} style={index(i)}>
          <path className={styles.wire} d={d} />
          <path className={styles.pulse} d={d} pathLength={100} />
          <rect x="6" y={14 + i * 60} width="90" height="32" rx="3" />
          <text x="51" y={35 + i * 60}>
            {['api', 'web', 'infra'][i]}
          </text>
        </g>
      ))}
      <path className={styles.wire} d="M236 90H322" />
      <path className={clsx(styles.pulse, styles.answer)} d="M236 90H322" pathLength={100} />
      <circle className={styles.core} cx="208" cy="90" r="30" />
      <g className={styles.corePaw} transform="translate(208 90) scale(.4) translate(-50 -52)">
        <PawShapes />
      </g>
    </svg>
  );
}

const LINE_WIDTHS = [92, 74, 86, 61, 95, 70, 83, 58, 77] as const;
const BUDGET_LINES = 6;

function BudgetFigure(): ReactNode {
  return (
    <div className={styles.budget} aria-hidden="true">
      {LINE_WIDTHS.map((w, i) => (
        <span
          key={w}
          className={i < BUDGET_LINES ? styles.kept : styles.cut}
          style={{...index(i), width: `${w}%`}}
        />
      ))}
      <span className={styles.cap}>budget</span>
    </div>
  );
}

function ToolsFigure(): ReactNode {
  return (
    <ul className={styles.tools}>
      {MCP_TOOLS.map((tool, i) => (
        <li key={tool} style={index(i)}>
          {tool}
        </li>
      ))}
    </ul>
  );
}

function Mechanism({
  title,
  wide = false,
  figure,
  children,
}: {
  title: string;
  wide?: boolean;
  figure: ReactNode;
  children: ReactNode;
}): ReactNode {
  const ref = useRef<HTMLElement>(null);
  const seen = useSeen(ref, 0.45);
  return (
    <article
      ref={ref}
      className={clsx(styles.cell, wide && styles.wide)}
      data-seen={seen ? '' : undefined}>
      <div className={styles.figure}>{figure}</div>
      <h3>{title}</h3>
      <p>{children}</p>
    </article>
  );
}

const FIGURES = {
  trigrams: TrigramFigure,
  daemon: DaemonFigure,
  budget: BudgetFigure,
} as const;

/** One of the home page drawings on its own, for the docs page that explains it. */
export function MechanismFigure({
  name,
  caption,
}: {
  name: keyof typeof FIGURES;
  caption: string;
}): ReactNode {
  const ref = useRef<HTMLElement>(null);
  const seen = useSeen(ref, 0.45);
  const Drawing = FIGURES[name];
  return (
    <figure
      ref={ref}
      className={clsx(styles.cell, styles.plate)}
      data-seen={seen ? '' : undefined}>
      <div className={styles.figure}>
        <Drawing />
      </div>
      <figcaption>{caption}</figcaption>
    </figure>
  );
}

/** Four moving parts, each drawn doing the thing its caption says. */
export function Mechanisms(): ReactNode {
  return (
    <div className={styles.grid}>
      <Mechanism wide title="A memory-mapped trigram index" figure={<TrigramFigure />}>
        A query is cut into three-byte pieces that look up candidate files in{' '}
        <code>base.bgi</code> and <code>delta.bgi</code>. The index only
        nominates: every match is verified against live file content, so a stale
        index can over-include but never hides a hit.
      </Mechanism>
      <Mechanism title="One resident daemon" figure={<DaemonFigure />}>
        Serves every repo you have over authenticated loopback TCP, with a
        256-bit token in a <code>0600</code> file. Watch events drain at query
        time, for 0&nbsp;ms of freshness lag.
      </Mechanism>
      <Mechanism title="Output that fits a budget" figure={<BudgetFigure />}>
        Per-file caps and a hard token budget, measured on the rendered output
        at 4 bytes per token. Text, <code>-l</code> or stable JSON, never a
        4,000-line surprise.
      </Mechanism>
      <Mechanism wide title="Seven MCP tools" figure={<ToolsFigure />}>
        The MCP server and the native integrations for six agents are wired
        offline by one command: <code>spoor setup</code>.
      </Mechanism>
    </div>
  );
}
