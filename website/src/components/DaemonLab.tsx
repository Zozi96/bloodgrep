import {useRef, useState, type ReactNode} from 'react';
import clsx from 'clsx';
import {panOf, play, playAll} from '@site/src/lib/sound';
import {PawShapes} from './BloodPrimitives';
import {Lab} from './Lab';
import {Rolling} from './Rolling';
import styles from './DaemonLab.module.css';

const REPOS = [
  {name: 'api', files: ['auth.rs', 'routes.rs', 'token.rs']},
  {name: 'web', files: ['cart.tsx', 'login.tsx', 'theme.css']},
  {name: 'infra', files: ['deploy.sh', 'dns.tf', 'queue.tf']},
] as const;

const WIRES = ['M0 24C62 24 38 90 100 90', 'M0 90H100', 'M0 156C62 156 38 90 100 90'];

type Said =
  | {kind: 'idle'}
  | {kind: 'edited'; path: string}
  | {kind: 'answered'; drained: number};

/** Edits wait at the daemon; a search takes them in before it answers. */
export function DaemonLab(): ReactNode {
  const [runs, setRuns] = useState<readonly number[]>([0, 0, 0]);
  const [answers, setAnswers] = useState(0);
  const [waiting, setWaiting] = useState(0);
  const [said, setSaid] = useState<Said>({kind: 'idle'});
  const next = useRef(0);

  const edit = (repo: number, x: number) => {
    const {name, files} = REPOS[repo]!;
    play('twig', {pan: panOf(x), level: repo / 2});
    setRuns((all) => all.map((n, i) => (i === repo ? n + 1 : n)));
    setWaiting((n) => n + 1);
    setSaid({kind: 'edited', path: `${name}/${files[next.current % files.length]}`});
    next.current += 1;
  };

  const search = () => {
    playAll([
      {sound: 'step', pan: 0.1},
      {sound: 'found', at: 0.3, pan: 0.35},
    ]);
    setAnswers((n) => n + 1);
    setSaid({kind: 'answered', drained: waiting});
    setWaiting(0);
  };

  const events = (n: number) => `${n} ${n === 1 ? 'event' : 'events'}`;

  return (
    <Lab about="one daemon, three repos." prompt="edit a file, then search.">
      <div className={styles.stage}>
        <div className={styles.repos}>
          {REPOS.map(({name}, i) => (
            <button
              key={name}
              type="button"
              aria-label={`Edit a file in ${name}`}
              onClick={(e) => edit(i, e.currentTarget.getBoundingClientRect().left)}>
              {name}
            </button>
          ))}
        </div>

        <svg
          className={styles.wires}
          viewBox="0 0 100 180"
          preserveAspectRatio="none"
          aria-hidden="true">
          {WIRES.map((d, i) => (
            <g key={d}>
              <path className={styles.wire} d={d} />
              {runs[i]! > 0 && (
                <path key={runs[i]} className={styles.pulse} d={d} />
              )}
            </g>
          ))}
        </svg>

        <div
          key={answers}
          className={clsx(styles.core, answers > 0 && styles.beats)}
          data-waiting={waiting > 0 ? '' : undefined}
          aria-hidden="true">
          <svg viewBox="8 10 84 80">
            <PawShapes />
          </svg>
          <span className={styles.badge}>
            <Rolling text={String(waiting)} />
          </span>
        </div>

        <svg
          className={clsx(styles.wires, styles.out)}
          viewBox="0 0 100 180"
          preserveAspectRatio="none"
          aria-hidden="true">
          <path className={styles.wire} d="M0 90H100" />
          {answers > 0 && (
            <path
              key={answers}
              className={clsx(styles.pulse, styles.answer)}
              d="M0 90H100"
            />
          )}
        </svg>

        <button type="button" className={styles.search} onClick={search}>
          search
        </button>
      </div>

      <p className={styles.said} aria-live="polite">
        {said.kind === 'idle' && 'nothing has changed yet.'}
        {said.kind === 'edited' && (
          <>
            <b>{said.path}</b> changed. {events(waiting)}{' '}
            {waiting === 1 ? 'waits' : 'wait'} at the daemon.
          </>
        )}
        {said.kind === 'answered' && (
          <>
            {said.drained === 0
              ? 'nothing was waiting. answered at once.'
              : `${events(said.drained)} drained first, then answered.`}{' '}
            <b>nothing stale.</b>
          </>
        )}
      </p>
    </Lab>
  );
}
