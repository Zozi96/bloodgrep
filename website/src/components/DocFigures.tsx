import {
  useRef,
  type CSSProperties,
  type ReactNode,
} from 'react';
import clsx from 'clsx';
import {useSeen} from '@site/src/lib/motion';
import {PawShapes, SpoorPaw} from './BloodPrimitives';
import {InkLink} from './InkLink';
import styles from './DocFigures.module.css';

const index = (i: number) => ({'--i': i}) as CSSProperties;

/** A drawing that holds its first frame until it is in view, then plays once. */
function Plate({
  caption,
  children,
}: {
  caption: ReactNode;
  children: ReactNode;
}): ReactNode {
  const ref = useRef<HTMLElement>(null);
  const seen = useSeen(ref);
  return (
    <figure ref={ref} className={styles.plate} data-seen={seen ? '' : undefined}>
      <div aria-hidden="true">{children}</div>
      <figcaption>{caption}</figcaption>
    </figure>
  );
}

const COLS = 34;
const ROWS = 7;
const NOMINATED = new Set([19, 44, 63, 92, 110, 131, 150, 178, 203, 221]);
const MATCHED = new Set([63, 178]);

/** One path per group of strokes, so the whole field is three elements. */
const strokes = (wanted: (i: number) => boolean) =>
  Array.from({length: COLS * ROWS}, (_, i) => i)
    .filter(wanted)
    .map((i) => {
      const x = (i % COLS) * 20 + 14 + ((i * 7) % 5);
      const y = Math.floor(i / COLS) * 24 + 8;
      return `M${x} ${y + 15}l${((i * 13) % 7) - 3}-15`;
    })
    .join('');

const REST = strokes((i) => !NOMINATED.has(i));
const CANDIDATES = strokes((i) => NOMINATED.has(i) && !MATCHED.has(i));
const HITS = strokes((i) => MATCHED.has(i));

/** Every file, the few the index nominates, the ones that really match. */
export function NominationFigure(): ReactNode {
  return (
    <Plate caption="The index rules files out. Only reading a file can call it a match.">
      <svg className={styles.field} viewBox="0 0 700 180">
        <path className={styles.rest} d={REST} />
        <path className={styles.candidates} d={CANDIDATES} />
        <path className={styles.hits} d={HITS} />
      </svg>
      <ol className={styles.key}>
        <li style={index(0)}>Every file</li>
        <li style={index(1)}>Nominated by the index</li>
        <li style={index(2)}>Verified in the file</li>
      </ol>
    </Plate>
  );
}

const SENT = [88, 64, 76] as const;
const FRESH = [82, 58, 70] as const;

/** The same session searches twice; lines it already has come back as one. */
export function SessionMemoryFigure(): ReactNode {
  return (
    <Plate caption="Lines the agent already has shrink to one reference. The room goes to new ones.">
      <div className={styles.replies}>
        <div className={styles.reply}>
          <b>First search</b>
          {SENT.map((w, i) => (
            <span key={w} className={styles.line} style={{...index(i), width: `${w}%`}} />
          ))}
        </div>
        <div className={styles.reply}>
          <b>Next search, same session</b>
          <code className={styles.reference}>
            [in context: src/auth.rs:40-41, unchanged]
          </code>
          {FRESH.map((w, i) => (
            <span
              key={w}
              className={clsx(styles.line, styles.fresh)}
              style={{...index(i), width: `${w}%`}}
            />
          ))}
        </div>
      </div>
    </Plate>
  );
}

const CALLS = [
  {command: 'rg refund_handler', redirected: true},
  {command: 'rg TODO | wc -l', redirected: false},
  {command: 'grep retry src/api.py', redirected: false},
] as const;

/** What the hook does with three searches an agent might run. */
export function HookFigure(): ReactNode {
  return (
    <Plate caption="In an indexed repo: a plain search goes to spoor; a pipeline or a single-file search runs as it is.">
      <ul className={styles.calls}>
        {CALLS.map(({command, redirected}, i) => (
          <li
            key={command}
            className={clsx(redirected && styles.redirected)}
            style={index(i)}>
            <code>{command}</code>
            <span className={styles.wire} />
            <span className={styles.end}>
              {redirected && (
                <svg viewBox="8 10 84 80" fill="currentColor">
                  <PawShapes />
                </svg>
              )}
              {redirected ? 'spoor' : 'untouched'}
            </span>
          </li>
        ))}
      </ul>
    </Plate>
  );
}

/** Values worth remembering, set as large as the benchmark figures. */
export function Numbers({
  items,
}: {
  items: readonly {value: string; label: string; note?: ReactNode}[];
}): ReactNode {
  const ref = useRef<HTMLDListElement>(null);
  const seen = useSeen(ref);
  return (
    <dl ref={ref} className={styles.numbers} data-seen={seen ? '' : undefined}>
      {items.map(({value, label, note}, i) => (
        <div key={label} style={index(i)}>
          <dt>
            {label}
            {note && <small>{note}</small>}
          </dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A short run of stops along one trail: across on wide screens, down on phones. */
export function Trail({
  stops,
}: {
  stops: readonly {title: string; body: ReactNode}[];
}): ReactNode {
  return (
    <ol className="archFlow archFlow--across">
      {stops.map(({title, body}, i) => (
        <li key={title} className="archStep" style={index(i)}>
          <span className="archBadge" aria-hidden="true" />
          <div className="archStepBody">
            <div className="archStepTitle">{title}</div>
            <p>{body}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

/** Where to go next: the ink cells of the home page. */
export function NextPages({
  pages,
}: {
  pages: readonly {title: string; sub: string; to: string}[];
}): ReactNode {
  return (
    <ul className={styles.next}>
      {pages.map(({title, sub, to}) => (
        <li key={to}>
          <InkLink to={to} className={styles.nextCell}>
            <b>{title}</b>
            <span>{sub}</span>
            <SpoorPaw className={styles.nextPaw} />
          </InkLink>
        </li>
      ))}
    </ul>
  );
}

export function Terms({children}: {children: ReactNode}): ReactNode {
  return <dl className={styles.terms}>{children}</dl>;
}

export function Term({
  name,
  children,
}: {
  name: string;
  children: ReactNode;
}): ReactNode {
  return (
    <div id={name.toLowerCase().replaceAll(' ', '-')}>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  );
}
