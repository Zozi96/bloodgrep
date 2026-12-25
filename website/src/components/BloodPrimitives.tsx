import {useRef, type CSSProperties, type ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import {useSeen} from '@site/src/lib/motion';

/** The bare paw shapes on their 0–100 grid, for use inside another SVG. */
export function PawShapes() {
  return (
    <>
      <ellipse cx="17.5" cy="43" rx="8.2" ry="12.2" transform="rotate(-26 17.5 43)" />
      <ellipse cx="38" cy="25.5" rx="8.6" ry="13.2" transform="rotate(-10 38 25.5)" />
      <ellipse cx="62" cy="25.5" rx="8.6" ry="13.2" transform="rotate(10 62 25.5)" />
      <ellipse cx="82.5" cy="43" rx="8.2" ry="12.2" transform="rotate(26 82.5 43)" />
      <path d="M 50 45 C 62 45 71 57 75 71 C 78 81.5 71 89 61 87 C 56 86 54 83 50 83 C 46 83 44 86 39 87 C 29 89 22 81.5 25 71 C 29 57 38 45 50 45 Z" />
    </>
  );
}

/** Canonical spoor geometric paw-print mark (matching docs/assets/spoor.svg). */
export function SpoorPaw({
  className,
  style,
}: {
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <svg
      className={className}
      style={style}
      viewBox="8 10 84 80"
      fill="currentColor"
      aria-hidden="true">
      <PawShapes />
    </svg>
  );
}

/** Authentic Blood drop silhouette (cropped tightly to ink bounds from anomalyco/blood). */
export function BloodDrop({className}: {className?: string}) {
  return (
    <svg
      className={className}
      viewBox="354 297.48 316 450.54"
      fill="currentColor"
      aria-hidden="true">
      <path d="M 494.75 307.36 A 20 20 0 0 1 529.25 307.36 L 648.24 510 A 158 158 0 1 1 375.76 510 Z" />
    </svg>
  );
}

/** Square-miter diagonal external link arrow seated at x-height on baseline. */
export function OutArrow({className}: {className?: string}) {
  return (
    <svg
      className={clsx('sp-out', className)}
      viewBox="0 0 12 12"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="square"
      strokeLinejoin="miter"
      aria-hidden="true">
      <path d="M2.25 9.75 9.5 2.5" vectorEffect="non-scaling-stroke" />
      <path d="M4.25 2.25H9.75V7.75" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

type BloodStampProps = {
  children: ReactNode;
  href?: string;
  to?: string;
  cut?: 1 | 2 | 3 | 4;
  className?: string;
};

/**
 * Blood's signature rubber-stamp inline highlight: bold uppercase ink-black
 * text over a separate crimson ink plate with worn edges (--sp-cut-1..4), so
 * glyphs remain crisp.
 */
export function BloodStamp({
  children,
  href,
  to,
  cut,
  className,
}: BloodStampProps) {
  const classes = clsx('sp-stamp', className);
  const dataCut = cut ? String(cut) : undefined;

  if (to) {
    return (
      <Link className={classes} to={to} data-cut={dataCut}>
        {children}
      </Link>
    );
  }

  if (href) {
    const isExternal = /^https?:\/\//.test(href);
    return (
      <a
        className={classes}
        href={href}
        data-cut={dataCut}
        target={isExternal ? '_blank' : undefined}
        rel={isExternal ? 'noopener noreferrer' : undefined}>
        {children}
      </a>
    );
  }

  return (
    <span className={classes} data-cut={dataCut}>
      {children}
    </span>
  );
}

const PRINTS = Array.from({length: 13}, (_, i) => i);
const DRIPS = [0, 1, 2, 3, 4, 5, 6] as const;

const index = (i: number) => ({'--i': i}) as CSSProperties;

/** A line of tracks between sections that walks across once it is in view. */
export function TrackLine({reverse = false}: {reverse?: boolean}) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useSeen(ref);
  return (
    <div
      ref={ref}
      className={clsx('sp-trackline', reverse && 'sp-trackline--reverse')}
      data-seen={seen ? '' : undefined}
      aria-hidden="true">
      {PRINTS.map((i) => (
        <SpoorPaw key={i} style={index(i)} />
      ))}
    </div>
  );
}

/** Ink running off the lower edge of a crimson band, once it is in view. */
export function BloodDrips({className}: {className?: string}) {
  const ref = useRef<HTMLDivElement>(null);
  const seen = useSeen(ref, 0.1);
  return (
    <div
      ref={ref}
      className={clsx('sp-drips', className)}
      data-seen={seen ? '' : undefined}
      aria-hidden="true">
      {DRIPS.map((i) => (
        <i key={i} style={index((i * 3) % DRIPS.length)}>
          <b />
        </i>
      ))}
    </div>
  );
}
