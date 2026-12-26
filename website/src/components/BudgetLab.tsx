import {
  Fragment,
  useMemo,
  useState,
  type ChangeEvent,
  type CSSProperties,
  type ReactNode,
} from 'react';
import {play} from '@site/src/lib/sound';
import {BYTES_PER_TOKEN, fit, matchLine, type Result} from '@site/src/lib/budget';
import {Lab} from './Lab';
import {Rolling} from './Rolling';
import styles from './BudgetLab.module.css';

const RESULTS: readonly Result[] = [
  {
    path: 'src/payments/api.py',
    matches: [
      {line: 2, text: 'from .refunds import refund_handler'},
      {line: 5, text: 'return refund_handler(req)'},
    ],
  },
  {
    path: 'src/payments/refunds.py',
    matches: [
      {line: 2, text: 'def refund_handler(request):'},
      {line: 31, text: 'log.info("refund_handler: %s", request.id)'},
      {line: 40, text: 'refund_handler.retries = 3'},
    ],
  },
  {
    path: 'src/jobs/nightly.py',
    matches: [
      {line: 18, text: 'queue.each(refund_handler)'},
      {line: 24, text: '# refund_handler is safe to run twice'},
    ],
  },
  {
    path: 'tests/test_refunds.py',
    matches: [{line: 9, text: 'assert refund_handler(req).ok'}],
  },
];
const EXAMINED = 2502;
const LEAST = 48;
const MOST = 148;
const STEP = 2;

const total = RESULTS.reduce((sum, {matches}) => sum + matches.length, 0);

/** Set the budget and see the page spoor would print for it. */
export function BudgetLab(): ReactNode {
  const [tokens, setTokens] = useState(124);
  const page = useMemo(() => fit(RESULTS, tokens, EXAMINED, 'src'), [tokens]);
  const shown = page.shown.reduce((sum, n) => sum + n, 0);

  const change = (e: ChangeEvent<HTMLInputElement>) => {
    const next = Number(e.currentTarget.value);
    const level = (next - LEAST) / (MOST - LEAST);
    const after = fit(RESULTS, next, EXAMINED, 'src').shown.reduce((sum, n) => sum + n, 0);
    // A notch ticks; a line that comes or goes is heavier.
    play(after === shown ? 'seed' : 'twig', {level, pan: level - 0.5});
    setTokens(next);
  };

  return (
    <Lab about="one search, a hard budget." prompt="drag it.">
      <div className={styles.dial}>
        <input
          type="range"
          min={LEAST}
          max={MOST}
          step={STEP}
          value={tokens}
          onChange={change}
          aria-label="Token budget"
          aria-valuetext={`${tokens} tokens, ${shown} of ${total} matches shown`}
          style={{'--at': (tokens - LEAST) / (MOST - LEAST)} as CSSProperties}
        />
        <p className={styles.read}>
          <span>
            <b>
              --budget <Rolling text={String(tokens)} />
            </b>
          </span>
          <span>
            <Rolling text={String(page.bytes)} /> of{' '}
            <Rolling text={String(tokens * BYTES_PER_TOKEN)} /> bytes printed
          </span>
        </p>
      </div>

      <pre className={styles.page} role="img" aria-label={`The page: ${shown} of ${total} matches shown. ${page.notice}`}>
        {RESULTS.map((result, f) => {
          const kept = page.shown[f] ?? 0;
          const header = page.headers[f];
          return (
            <Fragment key={result.path}>
              <span className={styles.line} data-cut={header ? undefined : ''}>
                <span className={styles.path}>{header ?? result.path}</span>
              </span>
              {result.matches.map((match, m) => (
                <span
                  key={match.line}
                  className={styles.line}
                  data-cut={m < kept ? undefined : ''}>
                  <span>{matchLine(match)}</span>
                </span>
              ))}
            </Fragment>
          );
        })}
        <span className={styles.scope}>{page.scope}</span>
        <span className={styles.notice}>{page.notice || ' '}</span>
      </pre>
    </Lab>
  );
}
