import {
  useId,
  useMemo,
  useState,
  type CSSProperties,
  type ChangeEvent,
  type ReactNode,
} from 'react';
import clsx from 'clsx';
import {play} from '@site/src/lib/sound';
import {FILES, FILE_COUNT, filesWith, look} from '@site/src/lib/tinyIndex';
import {InkTabs, type InkTab} from './InkTabs';
import {Lab} from './Lab';
import {Rolling} from './Rolling';
import styles from './QueryLab.module.css';

type Preset = 'rare' | 'common' | 'short';

const PRESETS: readonly InkTab<Preset>[] = [
  {id: 'rare', label: 'Rare name'},
  {id: 'common', label: 'Common word'},
  {id: 'short', label: 'Too short'},
];
const QUERIES: Record<Preset, string> = {
  rare: 'refund_handler',
  common: 'handler',
  short: 'id',
};

const COLS = 34;
const SHOWN = 4;

/** One stroke per file, leaning a little, like the grass of the home page. */
const STROKES = FILES.map((_, i) => {
  const x = (i % COLS) * 20 + 14 + ((i * 7) % 5);
  const y = Math.floor(i / COLS) * 24 + 8;
  return `M${x} ${y + 15}l${((i * 13) % 7) - 3}-15`;
});

const plural = (n: number, one: string, many = `${one}s`) => (n === 1 ? one : many);

function Line({text, query, hit}: {text: string; query: string; hit: boolean}): ReactNode {
  const at = hit ? text.indexOf(query) : -1;
  if (at < 0) return text;
  return (
    <>
      {text.slice(0, at)}
      <mark>{query}</mark>
      {text.slice(at + query.length)}
    </>
  );
}

/** Type a query and watch an index rule files out, and reading settle the rest. */
export function QueryLab(): ReactNode {
  const idBase = useId();
  const [preset, setPreset] = useState<Preset>('rare');
  const [query, setQuery] = useState(QUERIES.rare);
  const [held, setHeld] = useState<string>();
  const {pieces, nominated, verified} = useMemo(() => look(query), [query]);
  const withHeld = held && pieces.includes(held) ? filesWith(held) : undefined;

  const choose = (next: Preset) => {
    setPreset(next);
    setQuery(QUERIES[next]);
    setHeld(undefined);
  };

  const type = (e: ChangeEvent<HTMLInputElement>) => {
    const next = e.currentTarget.value;
    play('scratch');
    // The knock is for a name that has just been found, not for every letter.
    if (verified.size === 0 && look(next).verified.size > 0) play('found', {at: 0.05});
    setQuery(next);
  };

  // What matched first, then what only looked like it.
  const listed = [...nominated]
    .sort((a, b) => Number(verified.has(b)) - Number(verified.has(a)))
    .slice(0, SHOWN);
  const blind = query !== '' && pieces.length === 0;

  return (
    <Lab
      about={`${FILE_COUNT} made-up files, indexed in this page.`}
      prompt="type a query."
      controls={
        <InkTabs
          tabs={PRESETS}
          active={preset}
          onChange={choose}
          label="Example queries"
          idBase={idBase}
        />
      }>
      <div
        role="tabpanel"
        id={`${idBase}-panel-${preset}`}
        aria-labelledby={`${idBase}-tab-${preset}`}>
        <input
          className={styles.query}
          value={query}
          onChange={type}
          maxLength={18}
          size={18}
          aria-label="Query"
          placeholder="type here"
          spellCheck={false}
          autoCapitalize="none"
          autoCorrect="off"
          autoComplete="off"
        />

        <div className={styles.pieces}>
          {pieces.map((piece) => (
            <button
              key={piece}
              type="button"
              aria-pressed={held === piece}
              aria-label={`Files with the piece ${piece}`}
              onClick={() => {
                play('twig', {level: pieces.indexOf(piece) / pieces.length});
                setHeld(held === piece ? undefined : piece);
              }}>
              {piece}
            </button>
          ))}
          {blind && (
            <span className={styles.blind}>
              under three bytes there is no piece to look up
            </span>
          )}
        </div>

        <svg className={styles.files} viewBox="0 0 700 176" aria-hidden="true">
          {STROKES.map((d, i) => (
            <path
              key={d}
              d={d}
              className={clsx(
                nominated.has(i) && styles.nominated,
                verified.has(i) && styles.verified,
                withHeld?.has(i) && styles.held,
              )}
              style={{'--c': i % COLS} as CSSProperties}
            />
          ))}
        </svg>

        <p className={styles.count} aria-live="polite">
          {withHeld ? (
            <span>
              <b>{held}</b> is in <Rolling text={String(withHeld.size)} />{' '}
              {plural(withHeld.size, 'file')}
            </span>
          ) : (
            <>
              <span>
                <Rolling text={String(FILE_COUNT)} /> files
              </span>
              <span className={styles.keyNominated}>
                <Rolling text={String(nominated.size)} />{' '}
                {blind ? 'to read, all of them' : 'nominated'}
              </span>
              <span className={styles.keyVerified}>
                <Rolling text={String(verified.size)} /> verified
              </span>
            </>
          )}
        </p>

        <ol className={styles.reads}>
          {listed.map((i) => {
            const {path, line} = FILES[i]!;
            const hit = verified.has(i);
            return (
              <li key={i} data-hit={hit ? '' : undefined}>
                <span className={styles.path}>{path}</span>
                <code>
                  <Line text={line} query={query} hit={hit} />
                </code>
                <span className={styles.verdict}>{hit ? 'match' : 'read, no match'}</span>
              </li>
            );
          })}
        </ol>
      </div>
    </Lab>
  );
}
