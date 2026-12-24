import React, {
  type ComponentPropsWithoutRef,
  type ReactElement,
  type ReactNode,
} from 'react';
import clsx from 'clsx';

type ElementProps = {
  children?: ReactNode;
  className?: string;
  scope?: string;
  'data-label'?: string;
};

function isElementWithProps(node: ReactNode): node is ReactElement<ElementProps> {
  return React.isValidElement<ElementProps>(node);
}

function extractText(node: ReactNode): string {
  if (typeof node === 'string' || typeof node === 'number') {
    return String(node);
  }
  if (Array.isArray(node)) {
    return node.map(extractText).join('');
  }
  if (isElementWithProps(node)) {
    return extractText(node.props.children);
  }
  return '';
}

function enhanceThead(
  thead: ReactElement<ElementProps>,
): {node: ReactElement<ElementProps>; headers: string[]} {
  const headers: string[] = [];
  let capturedHeaderRow = false;

  const nextChildren = React.Children.map(thead.props.children, (row) => {
    if (!isElementWithProps(row) || row.type !== 'tr') {
      return row;
    }

    const isFirstRow = !capturedHeaderRow;
    capturedHeaderRow = true;

    const nextCells = React.Children.map(row.props.children, (cell) => {
      if (!isElementWithProps(cell) || cell.type !== 'th') {
        return cell;
      }

      if (isFirstRow) {
        headers.push(extractText(cell.props.children).trim());
      }

      if (cell.props.scope) {
        return cell;
      }

      return React.cloneElement(cell, {scope: 'col'});
    });

    return React.cloneElement(row, undefined, nextCells);
  });

  return {
    node: React.cloneElement(thead, undefined, nextChildren),
    headers,
  };
}

function enhanceTbodyWithLabels(
  tbody: ReactElement<ElementProps>,
  headers: string[],
): ReactElement<ElementProps> {
  const nextRows = React.Children.map(tbody.props.children, (row) => {
    if (!isElementWithProps(row) || row.type !== 'tr') {
      return row;
    }

    let colIdx = 0;
    const nextCells = React.Children.map(row.props.children, (cell) => {
      if (!isElementWithProps(cell)) {
        return cell;
      }

      if (cell.type !== 'td' && cell.type !== 'th') {
        return cell;
      }

      const label = headers[colIdx] ?? '';
      colIdx += 1;

      if (cell.type !== 'td' || cell.props['data-label']) {
        return cell;
      }

      return React.cloneElement(cell, {'data-label': label});
    });

    return React.cloneElement(row, undefined, nextCells);
  });

  return React.cloneElement(tbody, undefined, nextRows);
}

export default function ResponsiveTable({
  children,
  className,
  ...props
}: ComponentPropsWithoutRef<'table'>): ReactNode {
  const childArray = React.Children.toArray(children);
  let headers: string[] = [];
  let theadIndex = -1;
  let enhancedThead: ReactElement<ElementProps> | null = null;

  childArray.forEach((child, idx) => {
    if (theadIndex === -1 && isElementWithProps(child) && child.type === 'thead') {
      const result = enhanceThead(child);
      headers = result.headers;
      enhancedThead = result.node;
      theadIndex = idx;
    }
  });

  const colCount = headers.length;

  if (colCount === 0) {
    return (
      <div className="rtWrap">
        <table {...props} className={clsx('rtTable', className)}>
          {children}
        </table>
      </div>
    );
  }

  const enhancedChildren = childArray.map((child, idx) => {
    if (idx === theadIndex && enhancedThead) {
      return enhancedThead;
    }
    if (
      colCount <= 3 &&
      isElementWithProps(child) &&
      child.type === 'tbody'
    ) {
      return enhanceTbodyWithLabels(child, headers);
    }
    return child;
  });

  if (colCount <= 3) {
    return (
      <div className="rtWrap rtCardWrap">
        <table {...props} className={clsx('rtTable rtCardTable', className)}>
          {enhancedChildren}
        </table>
      </div>
    );
  }

  const previewHeaders = headers.slice(0, 4).filter(Boolean).join(', ');
  const regionLabel = previewHeaders
    ? `Comparison table: ${previewHeaders}${headers.length > 4 ? ', and more columns' : ''}`
    : 'Comparison table';

  return (
    <div className="rtMatrixOuter">
      <div className="rtScrollHint" aria-hidden="true">
        Swipe to compare all columns →
      </div>
      <div
        className="rtMatrixScroll"
        tabIndex={0}
        role="region"
        aria-label={regionLabel}>
        <table {...props} className={clsx('rtTable rtMatrixTable', className)}>
          {enhancedChildren}
        </table>
      </div>
    </div>
  );
}
