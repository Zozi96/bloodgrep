import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';

/** Canonical spoor geometric paw-print mark (0–100 grid, matching docs/assets/spoor.svg). */
export function SpoorPaw({className}: {className?: string}) {
  return (
    <svg
      className={className}
      viewBox="8 10 84 80"
      fill="currentColor"
      aria-hidden="true">
      <ellipse cx="17.5" cy="43" rx="8.2" ry="12.2" transform="rotate(-26 17.5 43)" />
      <ellipse cx="38" cy="25.5" rx="8.6" ry="13.2" transform="rotate(-10 38 25.5)" />
      <ellipse cx="62" cy="25.5" rx="8.6" ry="13.2" transform="rotate(10 62 25.5)" />
      <ellipse cx="82.5" cy="43" rx="8.2" ry="12.2" transform="rotate(26 82.5 43)" />
      <path d="M 50 45 C 62 45 71 57 75 71 C 78 81.5 71 89 61 87 C 56 86 54 83 50 83 C 46 83 44 86 39 87 C 29 89 22 81.5 25 71 C 29 57 38 45 50 45 Z" />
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
 * text over a separate crimson ink plate worn by an SVG displacement filter
 * (#sp-stamp-ink-1..4) so glyphs remain crisp.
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

/**
 * Hero lockup combining the canonical crimson spoor paw mark (printed edge
 * via #sp-ink), bold typographic wordmark, hairline divider, and an interactive
 * Blood chop-stamp linking to blood-lang.org.
 */
export function SpoorLockup({className}: {className?: string}) {
  return (
    <div className={clsx('sp-lockup', className)}>
      <div className="sp-lockup-brand">
        <SpoorPaw className="sp-lockup-paw" />
        <span className="sp-lockup-word">spoor</span>
      </div>
      <span className="sp-lockup-sep" aria-hidden="true" />
      <a
        className="sp-chop-stamp"
        href="https://blood-lang.org/"
        target="_blank"
        rel="noopener noreferrer"
        aria-label="Written in Blood — visit blood-lang.org">
        <BloodDrop className="sp-chop-drop" />
        <span className="sp-chop-label">IN BLOOD</span>
      </a>
    </div>
  );
}

/**
 * Subtle decorative ascending stride of four fading paw prints echoing
 * social-card.png without adding visual clutter.
 */
export function PawTrail({className}: {className?: string}) {
  return (
    <svg
      className={clsx('sp-paw-trail', className)}
      viewBox="0 0 380 420"
      fill="currentColor"
      aria-hidden="true">
      <g transform="translate(24 316) rotate(-26) scale(0.82)" opacity="0.22">
        <ellipse cx="17.5" cy="43" rx="8.2" ry="12.2" transform="rotate(-26 17.5 43)" />
        <ellipse cx="38" cy="25.5" rx="8.6" ry="13.2" transform="rotate(-10 38 25.5)" />
        <ellipse cx="62" cy="25.5" rx="8.6" ry="13.2" transform="rotate(10 62 25.5)" />
        <ellipse cx="82.5" cy="43" rx="8.2" ry="12.2" transform="rotate(26 82.5 43)" />
        <path d="M 50 45 C 62 45 71 57 75 71 C 78 81.5 71 89 61 87 C 56 86 54 83 50 83 C 46 83 44 86 39 87 C 29 89 22 81.5 25 71 C 29 57 38 45 50 45 Z" />
      </g>
      <g transform="translate(128 214) rotate(-18) scale(0.72)" opacity="0.16">
        <ellipse cx="17.5" cy="43" rx="8.2" ry="12.2" transform="rotate(-26 17.5 43)" />
        <ellipse cx="38" cy="25.5" rx="8.6" ry="13.2" transform="rotate(-10 38 25.5)" />
        <ellipse cx="62" cy="25.5" rx="8.6" ry="13.2" transform="rotate(10 62 25.5)" />
        <ellipse cx="82.5" cy="43" rx="8.2" ry="12.2" transform="rotate(26 82.5 43)" />
        <path d="M 50 45 C 62 45 71 57 75 71 C 78 81.5 71 89 61 87 C 56 86 54 83 50 83 C 46 83 44 86 39 87 C 29 89 22 81.5 25 71 C 29 57 38 45 50 45 Z" />
      </g>
      <g transform="translate(216 116) rotate(-28) scale(0.62)" opacity="0.11">
        <ellipse cx="17.5" cy="43" rx="8.2" ry="12.2" transform="rotate(-26 17.5 43)" />
        <ellipse cx="38" cy="25.5" rx="8.6" ry="13.2" transform="rotate(-10 38 25.5)" />
        <ellipse cx="62" cy="25.5" rx="8.6" ry="13.2" transform="rotate(10 62 25.5)" />
        <ellipse cx="82.5" cy="43" rx="8.2" ry="12.2" transform="rotate(26 82.5 43)" />
        <path d="M 50 45 C 62 45 71 57 75 71 C 78 81.5 71 89 61 87 C 56 86 54 83 50 83 C 46 83 44 86 39 87 C 29 89 22 81.5 25 71 C 29 57 38 45 50 45 Z" />
      </g>
      <g transform="translate(302 28) rotate(-20) scale(0.54)" opacity="0.06">
        <ellipse cx="17.5" cy="43" rx="8.2" ry="12.2" transform="rotate(-26 17.5 43)" />
        <ellipse cx="38" cy="25.5" rx="8.6" ry="13.2" transform="rotate(-10 38 25.5)" />
        <ellipse cx="62" cy="25.5" rx="8.6" ry="13.2" transform="rotate(10 62 25.5)" />
        <ellipse cx="82.5" cy="43" rx="8.2" ry="12.2" transform="rotate(26 82.5 43)" />
        <path d="M 50 45 C 62 45 71 57 75 71 C 78 81.5 71 89 61 87 C 56 86 54 83 50 83 C 46 83 44 86 39 87 C 29 89 22 81.5 25 71 C 29 57 38 45 50 45 Z" />
      </g>
    </svg>
  );
}
