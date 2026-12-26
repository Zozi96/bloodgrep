import {useCallback, useEffect, useRef, useState, type ReactNode} from 'react';
import clsx from 'clsx';
import {panOf, play} from '@site/src/lib/sound';
import styles from './CopyControl.module.css';

const RESET_MS = 1900;
const DROPS = [0, 1, 2, 3, 4, 5, 6] as const;

type CopyState = 'idle' | 'copied' | 'failed';

async function writeClipboard(text: string): Promise<boolean> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall through to the selection-based path below.
    }
  }
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch {
    ok = false;
  }
  area.remove();
  return ok;
}

const LABELS: Record<CopyState, string> = {
  idle: 'Copy',
  copied: 'Copied',
  failed: 'Press Ctrl+C',
};

/**
 * Copy button shared by docs code blocks and the hero install command.
 * Confirms with a crimson stamp, a drawn check and a small ink splash;
 * `onCopied` lets the host sweep ink across the text that was lifted.
 */
export function CopyControl({
  text,
  label,
  onCopied,
  compact = false,
}: {
  text: string;
  label: string;
  onCopied?: () => void;
  /** Drop the word on phones, leaving the icon, when it sits beside a command. */
  compact?: boolean;
}): ReactNode {
  const [state, setState] = useState<CopyState>('idle');
  const [run, setRun] = useState(0);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(timer.current), []);

  // A different command in the same slot starts from a clean state.
  useEffect(() => {
    window.clearTimeout(timer.current);
    setState('idle');
  }, [text]);

  const handleClick = useCallback(async (x: number) => {
    const ok = await writeClipboard(text);
    if (ok) play('stamp', {pan: panOf(x)});
    setState(ok ? 'copied' : 'failed');
    setRun((n) => n + 1);
    if (ok) onCopied?.();
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => setState('idle'), RESET_MS);
  }, [onCopied, text]);

  return (
    <button
      type="button"
      className={clsx('clean-btn', styles.button, compact && styles.compact)}
      data-state={state}
      aria-label={label}
      onClick={(e) => void handleClick(e.currentTarget.getBoundingClientRect().left)}>
      <span className={styles.plate} aria-hidden="true" />
      <svg className={styles.icon} viewBox="0 0 16 16" aria-hidden="true">
        <path className={styles.sheetBack} d="M10.5 2.5h-7a1 1 0 0 0-1 1v7" />
        <rect className={styles.sheetFront} x="5.5" y="5.5" width="8" height="8" rx="1" />
        <path className={styles.check} d="M3.2 8.6 6.6 12 13 4.6" pathLength={1} />
      </svg>
      <span className={styles.label} aria-hidden="true">
        {LABELS[state]}
      </span>
      {state === 'copied' ? (
        <span key={run} className={styles.splash} aria-hidden="true">
          {DROPS.map((i) => (
            <i key={i} />
          ))}
        </span>
      ) : null}
      <span className="visually-hidden" aria-live="polite">
        {state === 'idle' ? '' : LABELS[state]}
      </span>
    </button>
  );
}
