import type {ComponentProps, CSSProperties, ReactNode} from 'react';
import Heading from '@theme/Heading';
import {
  useDoc,
  useDocsSidebar,
} from '@docusaurus/plugin-content-docs/client';
import {SpoorPaw} from './BloodPrimitives';
import styles from './DocTitle.module.css';

/** Page title over the trail of the whole manual, walked as far as this page. */
export function DocTitle(props: ComponentProps<'h1'>): ReactNode {
  const {metadata} = useDoc();
  const pages = (useDocsSidebar()?.items ?? []).filter(
    (item) => item.type === 'link',
  );
  const here = pages.findIndex((item) => item.href === metadata.permalink);

  return (
    <>
      <div className={styles.mask}>
        <Heading as="h1" {...props} />
      </div>
      {here >= 0 && (
        <div className={styles.trail} aria-hidden="true">
          {pages.map((item, i) => (
            <SpoorPaw
              key={item.href}
              className={i <= here ? styles.walked : undefined}
              style={{'--i': i} as CSSProperties}
            />
          ))}
          <span className={styles.count}>
            {here + 1} of {pages.length}
          </span>
        </div>
      )}
    </>
  );
}
