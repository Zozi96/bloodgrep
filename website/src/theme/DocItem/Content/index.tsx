import {useRef, type ReactNode} from 'react';
import Content from '@theme-original/DocItem/Content';
import {useDoc} from '@docusaurus/plugin-content-docs/client';
import type {Props} from '@theme/DocItem/Content';
import {useInkIn} from '@site/src/lib/motion';

/** The stock page body, whose rules, tables and stamps ink in as they arrive. */
export default function DocItemContent(props: Props): ReactNode {
  const ref = useRef<HTMLDivElement>(null);
  useInkIn(ref, useDoc().metadata.permalink);
  return (
    <div ref={ref}>
      <Content {...props} />
    </div>
  );
}
