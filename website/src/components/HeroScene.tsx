import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import clsx from 'clsx';
import {useColorMode} from '@docusaurus/theme-common';
import {prefersReducedMotion} from '@site/src/lib/motion';
import {createTrackField, type TrackField} from './trackField';
import styles from './HeroScene.module.css';

const INDEX_CMD = ' index /tmp/hero/repo';
const SEARCH_CMD = ' search refund_handler /tmp/hero/repo';

/** What the terminal has printed so far. The server renders the final frame. */
const STEP = {
  blank: 0,
  indexing: 1,
  indexed: 2,
  searching: 3,
  firstHit: 4,
  secondHit: 5,
  done: 6,
} as const;

function Typed({text, count}: {text: string; count: number}): ReactNode {
  return (
    <>
      {text.slice(0, count)}
      <span className={styles.untyped}>{text.slice(count)}</span>
    </>
  );
}

/**
 * The hero picture and its caption, driven by one script:
 * 2,502 strokes, one per file in the recorded session. Indexing combs them
 * into order; the search walks a paw trail straight to the two files that match.
 */
export function HeroScene({
  fieldClassName,
  terminalClassName,
}: {
  fieldClassName?: string;
  terminalClassName?: string;
}): ReactNode {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const fieldRef = useRef<TrackField | null>(null);
  const timers = useRef<number[]>([]);
  const {colorMode} = useColorMode();

  const [step, setStep] = useState<number>(STEP.done);
  const [typedIndex, setTypedIndex] = useState(INDEX_CMD.length);
  const [typedSearch, setTypedSearch] = useState(SEARCH_CMD.length);
  const [ready, setReady] = useState(false);

  const play = useCallback(() => {
    const field = fieldRef.current;
    if (!field) return;
    timers.current.forEach((id) => window.clearTimeout(id));
    timers.current = [];
    const at = (ms: number, fn: () => void) => {
      timers.current.push(window.setTimeout(fn, ms));
    };
    const type = (start: number, text: string, set: (n: number) => void) => {
      // Two letters at a time: each step is a render, and phones feel them.
      for (let i = 2; i < text.length + 2; i += 2) {
        at(start + i * 17, () => set(Math.min(i, text.length)));
      }
      return start + text.length * 17;
    };

    field.scatter();
    setStep(STEP.blank);
    setTypedIndex(0);
    setTypedSearch(0);

    const run = type(500, INDEX_CMD, setTypedIndex) + 160;
    at(run, () => {
      setStep(STEP.indexing);
      field.comb();
    });
    at(run + 900, () => setStep(STEP.indexed));

    const query = type(run + 1300, SEARCH_CMD, setTypedSearch) + 160;
    at(query, () => {
      setStep(STEP.searching);
      field.track((hit) => {
        setStep(hit === 0 ? STEP.firstHit : STEP.secondHit);
        if (hit === 1) at(420, () => setStep(STEP.done));
      });
    });
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const field = createTrackField(canvas);
    fieldRef.current = field;
    if (prefersReducedMotion()) {
      field.settle();
    } else {
      play();
    }
    setReady(true);
    return () => {
      timers.current.forEach((id) => window.clearTimeout(id));
      timers.current = [];
      field.destroy();
      fieldRef.current = null;
    };
  }, [play]);

  // The strokes read their inks from CSS variables, so repaint on theme change.
  useEffect(() => {
    fieldRef.current?.repaint();
  }, [colorMode]);

  const from = (n: number) => clsx(step < n && styles.pending);

  return (
    <>
      <div className={clsx(styles.field, fieldClassName)}>
        <canvas ref={canvasRef} className={styles.canvas} aria-hidden="true" />
      </div>

      <div
        className={clsx(styles.terminal, terminalClassName)}
        data-ready={ready ? '' : undefined}>
        <div className={styles.bar}>
          <span className={styles.title}>2,502 files, two hold the answer</span>
          <button type="button" className={styles.replay} onClick={play}>
            Replay
          </button>
        </div>
        {/* &nbsp; keeps number+unit pairs together; <wbr /> breaks long paths
            only at a slash. */}
        <pre
          className={styles.body}
          role="img"
          aria-label="Real spoor session on a generated 2,502-file repository: indexing takes 44 milliseconds; a search for refund_handler lists both matching files completely, with a scope line reading 2502 examined, 2 matched.">
          <span className={styles.line}>
            <span className={styles.prompt}>$</span> <b>spoor</b>
            <Typed text={INDEX_CMD} count={typedIndex} />
          </span>
          <span className={clsx(styles.line, styles.dim, from(STEP.indexed))}>
            indexed 2502&nbsp;files, 1770&nbsp;trigrams, 143991&nbsp;postings
          </span>
          <span className={clsx(styles.line, styles.dim, from(STEP.indexed))}>
            index: 194603&nbsp;bytes in{' '}
            <span className={styles.stamp}>44&nbsp;ms</span>{' '}
            (collect+sort&nbsp;11, files&nbsp;9, postings&nbsp;0)
          </span>
          <span className={clsx(styles.line, from(STEP.indexed))}>
            <span className={styles.prompt}>$</span> <b>spoor</b>
            <Typed text={SEARCH_CMD} count={typedSearch} />
          </span>
          <span className={clsx(styles.line, styles.hit, from(STEP.firstHit))}>
            /tmp/hero/repo/<wbr />
            src/<wbr />
            payments/<wbr />
            api.py (2&nbsp;matches)
          </span>
          <span className={clsx(styles.match, from(STEP.firstHit))}>
            {'  '}L2: from .refunds import refund_handler
          </span>
          <span className={clsx(styles.match, from(STEP.firstHit))}>
            {'  '}L5: return refund_handler(req)
          </span>
          <span className={clsx(styles.line, styles.hit, from(STEP.secondHit))}>
            /tmp/hero/repo/<wbr />
            src/<wbr />
            payments/<wbr />
            refunds.py (1&nbsp;matches)
          </span>
          <span className={clsx(styles.match, from(STEP.secondHit))}>
            {'  '}L2: def refund_handler(request):
          </span>
          <span className={clsx(styles.line, styles.dim, from(STEP.done))}>
            scope: 2502&nbsp;examined, 2&nbsp;matched
          </span>
        </pre>
      </div>
    </>
  );
}
