import type {PointerEvent, ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import styles from './InkLink.module.css';

function markEntry(e: PointerEvent<HTMLElement>) {
  const box = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty('--ink-x', `${e.clientX - box.left}px`);
  e.currentTarget.style.setProperty('--ink-y', `${e.clientY - box.top}px`);
}

/** Link whose crimson ink spreads from wherever the pointer came in. */
export function InkLink({
  to,
  className,
  children,
}: {
  to: string;
  className?: string;
  children: ReactNode;
}): ReactNode {
  return (
    <Link to={to} className={clsx(styles.link, className)} onPointerEnter={markEntry} onPointerLeave={markEntry}>
      <span className={styles.ink} aria-hidden="true" />
      {children}
    </Link>
  );
}
