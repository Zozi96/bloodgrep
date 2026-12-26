import type {ReactNode} from 'react';
import clsx from 'clsx';
import styles from './Lab.module.css';

/**
 * A drawing that answers the visitor: what it is, what to do with it, and
 * the drawing. Used on the home page and in the docs.
 */
export function Lab({
  about,
  prompt,
  controls,
  action,
  children,
  className,
}: {
  /** What this is, in a few words. */
  about: ReactNode;
  /** What to do with it. */
  prompt: ReactNode;
  /** Tabs, if the drawing has more than one state to compare. */
  controls?: ReactNode;
  /** Something to do again, set at the far end. */
  action?: {label: string; run: () => void};
  children: ReactNode;
  className?: string;
}): ReactNode {
  const again = action && (
    <button type="button" className={styles.action} onClick={action.run}>
      {action.label}
    </button>
  );
  return (
    <div className={clsx(styles.lab, className)}>
      {controls && (
        <div className={styles.controls}>
          {controls}
          {again}
        </div>
      )}
      <div className={styles.lead}>
        <p>
          {about} <span className={styles.prompt}>{prompt}</span>
        </p>
        {!controls && again}
      </div>
      {children}
    </div>
  );
}
