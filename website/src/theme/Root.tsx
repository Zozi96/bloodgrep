import type {ReactNode} from 'react';
import {SheetInk} from '@site/src/components/SheetInk';

export default function Root({children}: {children: ReactNode}): ReactNode {
  return (
    <div className="sp-sheet-root">
      <SheetInk />
      {children}
    </div>
  );
}
