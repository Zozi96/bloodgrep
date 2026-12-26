import {
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from 'react';
import clsx from 'clsx';
import {useSeen} from '@site/src/lib/motion';
import {playAll, type Cue} from '@site/src/lib/sound';
import {PawShapes, SpoorPaw} from './BloodPrimitives';
import {InkLink} from './InkLink';
import styles from './DocFigures.module.css';

const index = (i: number) => ({'--i': i}) as CSSProperties;

/**
 * A drawing that holds its first frame until it is in view, then plays once.
 * Played again on request, it is also heard.
 */
function Plate({
  caption,
  cues,
  children,
}: {
  caption: ReactNode;
  cues: readonly Cue[];
  children: ReactNode;
}): ReactNode {
  const ref = useRef<HTMLElement>(null);
  const seen = useSeen(ref);
  const hush = useRef<() => void>(() => undefined);
  const [run, setRun] = useState(0);
  return (
    <figure ref={ref} className={styles.plate} data-seen={seen ? '' : undefined}>
      <button
        type="button"
        className={styles.replay}
        onClick={() => {
          hush.current();
          hush.current = playAll(cues);
          setRun((n) => n + 1);
        }}>
        replay
      </button>
      <div key={run} aria-hidden="true">
        {children}
      </div>
      <figcaption>{caption}</figcaption>
    </figure>
  );
}

const SENT = [88, 64, 76] as const;
const FRESH = [82, 58, 70] as const;

/** On the beat of the stylesheet's own delays. */
const SESSION_CUES: readonly Cue[] = [
  {sound: 'scratch', at: 0, pan: -0.4},
  {sound: 'scratch', at: 0.14, pan: -0.4},
  {sound: 'scratch', at: 0.28, pan: -0.4},
  {sound: 'stamp', at: 0.9, pan: 0.3, gain: 0.7},
  {sound: 'scratch', at: 1.5, pan: 0.4},
  {sound: 'scratch', at: 1.64, pan: 0.4},
  {sound: 'scratch', at: 1.78, pan: 0.4},
];

/** The same session searches twice; lines it already has come back as one. */
export function SessionMemoryFigure(): ReactNode {
  return (
    <Plate
      cues={SESSION_CUES}
      caption="Lines the agent already has shrink to one reference. The room goes to new ones.">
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

const CALL_CUES = CALLS.map(
  ({redirected}, i): Cue => ({
    sound: redirected ? 'found' : 'twig',
    at: 0.8 + i * 0.45,
    pan: 0.4,
  }),
);

/** What the hook does with three searches an agent might run. */
export function HookFigure(): ReactNode {
  return (
    <Plate
      cues={CALL_CUES}
      caption="In an indexed repo: a plain search goes to spoor; a pipeline or a single-file search runs as it is.">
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
