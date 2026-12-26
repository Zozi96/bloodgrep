import type {CSSProperties, ReactNode} from 'react';
import clsx from 'clsx';
import styles from './Rolling.module.css';

/**
 * Text whose digits roll to their next value, like the counter of a press.
 * Read aloud and copied, it is plain text.
 */
export function Rolling({
  text,
  className,
}: {
  text: string;
  className?: string;
}): ReactNode {
  return (
    <span className={clsx(styles.rolling, className)}>
      <span className="visually-hidden">{text}</span>
      <span aria-hidden="true">
        {[...text].map((char, i) => {
          // Counted from the right: units stay units when a number grows.
          const key = text.length - i;
          return /\d/.test(char) ? (
            <span
              key={`d${key}`}
              className={styles.reel}
              style={{'--digit': char, '--i': key} as CSSProperties}>
              <span className={styles.width}>{char}</span>
              <span className={styles.strip} />
            </span>
          ) : (
            <span key={`c${key}`}>{char}</span>
          );
        })}
      </span>
    </span>
  );
}
