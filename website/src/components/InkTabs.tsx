import {
  useEffect,
  useLayoutEffect,
  useRef,
  type KeyboardEvent,
  type ReactNode,
} from 'react';
import clsx from 'clsx';
import styles from './InkTabs.module.css';

const useIsoLayoutEffect =
  typeof window === 'undefined' ? useEffect : useLayoutEffect;

export type InkTab<T extends string> = {id: T; label: string};

/**
 * Tab list whose ink underline runs from the old tab to the new one.
 * Arrow keys, Home and End move the selection.
 */
export function InkTabs<T extends string>({
  tabs,
  active,
  onChange,
  label,
  idBase,
  className,
}: {
  tabs: readonly InkTab<T>[];
  active: T;
  onChange: (id: T) => void;
  label: string;
  idBase: string;
  className?: string;
}): ReactNode {
  const listRef = useRef<HTMLDivElement>(null);
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const activeIndex = Math.max(0, tabs.findIndex((t) => t.id === active));

  useIsoLayoutEffect(() => {
    const list = listRef.current;
    if (!list) return undefined;
    const place = () => {
      const tab = refs.current[activeIndex];
      if (!tab) return;
      list.style.setProperty('--ink-x', `${tab.offsetLeft}px`);
      list.style.setProperty('--ink-w', String(tab.offsetWidth));
    };
    place();
    if (typeof ResizeObserver === 'undefined') return undefined;
    const observer = new ResizeObserver(place);
    observer.observe(list);
    refs.current.forEach((tab) => tab && observer.observe(tab));
    return () => observer.disconnect();
  }, [activeIndex]);

  const handleKeyDown = (e: KeyboardEvent<HTMLButtonElement>, idx: number) => {
    const count = tabs.length;
    let next = -1;
    if (e.key === 'ArrowRight') next = (idx + 1) % count;
    else if (e.key === 'ArrowLeft') next = (idx - 1 + count) % count;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = count - 1;
    const target = tabs[next];
    if (!target) return;
    e.preventDefault();
    onChange(target.id);
    refs.current[next]?.focus();
  };

  return (
    <div
      ref={listRef}
      className={clsx(styles.tabs, className)}
      role="tablist"
      aria-label={label}>
      {tabs.map((tab, idx) => {
        const selected = tab.id === active;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              refs.current[idx] = el;
            }}
            type="button"
            role="tab"
            id={`${idBase}-tab-${tab.id}`}
            aria-controls={selected ? `${idBase}-panel-${tab.id}` : undefined}
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            className={styles.tab}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}>
            {tab.label}
          </button>
        );
      })}
      <span className={styles.ink} aria-hidden="true" />
    </div>
  );
}
