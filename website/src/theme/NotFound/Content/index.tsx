import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import type {Props} from '@theme/NotFound/Content';
import {TrackLine} from '@site/src/components/BloodPrimitives';
import styles from './styles.module.css';

export default function NotFoundContent({className}: Props): ReactNode {
  return (
    <main className={clsx(styles.page, className)}>
      <h1>The trail goes cold</h1>
      <p>There is no page at this address. It may have moved.</p>
      <p>
        Pick it up again from the <Link to="/">home page</Link> or the{' '}
        <Link to="/docs/intro">docs</Link>.
      </p>
      <TrackLine />
    </main>
  );
}
