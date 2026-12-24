const STAMP_CUTS = [7, 19, 31, 43] as const;

/**
 * Shared printed-sheet material mounted once at the root:
 * - Zero-size SVG (not display:none so filters stay active) defining #sp-ink
 *   and four worn rubber-stamp edge filters (#sp-stamp-ink-1..4).
 * - Two full-sheet pointer-events:none grain overlays (worn ink + paper tooth).
 * - Pure CSS scroll-driven crimson progress bar along the top edge.
 */
export function SheetInk() {
  return (
    <>
      <svg
        width={0}
        height={0}
        className="sp-ink-defs"
        aria-hidden="true"
        focusable="false">
        <defs>
          <filter
            id="sp-ink"
            x="-6%"
            y="-6%"
            width="112%"
            height="112%"
            colorInterpolationFilters="sRGB">
            <feTurbulence
              type="fractalNoise"
              baseFrequency="0.025 0.0325"
              numOctaves={2}
              seed={3}
              result="n"
            />
            <feDisplacementMap
              in="SourceGraphic"
              in2="n"
              scale={1.5}
              xChannelSelector="R"
              yChannelSelector="G"
            />
          </filter>
          {STAMP_CUTS.map((seed, i) => (
            <filter
              key={seed}
              id={`sp-stamp-ink-${i + 1}`}
              x="-12%"
              y="-25%"
              width="124%"
              height="150%"
              colorInterpolationFilters="sRGB">
              <feTurbulence
                type="fractalNoise"
                baseFrequency="0.055 0.085"
                numOctaves={2}
                seed={seed}
                result="n"
              />
              <feDisplacementMap
                in="SourceGraphic"
                in2="n"
                scale={3.0}
                xChannelSelector="R"
                yChannelSelector="G"
              />
            </filter>
          ))}
        </defs>
      </svg>
      <div className="sp-scroll-progress" aria-hidden="true" />
      <div className="sp-ink-grain" aria-hidden="true" />
      <div className="sp-ink-grain sp-ink-paper" aria-hidden="true" />
    </>
  );
}
