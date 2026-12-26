import {useEffect, type ReactNode} from 'react';
import {panOf, play} from '@site/src/lib/sound';

const LIGHT_THEME_COLOR = '#f5f2ec';
const DARK_THEME_COLOR = '#0a0a0a';

function syncHeadThemeMeta(): void {
  if (typeof document === 'undefined' || !document.head) {
    return;
  }

  const root = document.documentElement;
  const choice = root.getAttribute('data-theme-choice');
  const isExplicitOverride = choice === 'light' || choice === 'dark';

  // Keep <meta name="color-scheme"> aligned with user override or system default.
  const desiredColorScheme = isExplicitOverride ? choice : 'light dark';
  let colorSchemeMeta = document.head.querySelector<HTMLMetaElement>(
    'meta[name="color-scheme"]',
  );
  if (!colorSchemeMeta) {
    colorSchemeMeta = document.createElement('meta');
    colorSchemeMeta.name = 'color-scheme';
    document.head.prepend(colorSchemeMeta);
  }
  if (colorSchemeMeta.content !== desiredColorScheme) {
    colorSchemeMeta.content = desiredColorScheme;
  }

  // When an explicit light/dark override is active, place a non-media theme-color
  // meta before the media-scoped metas so browser chrome matches immediately.
  // In system mode, remove the override so the static media-scoped metas govern.
  const overrideMeta = document.head.querySelector<HTMLMetaElement>(
    'meta[name="theme-color"]:not([media])',
  );

  if (isExplicitOverride) {
    const desiredThemeColor =
      choice === 'light' ? LIGHT_THEME_COLOR : DARK_THEME_COLOR;
    if (overrideMeta) {
      if (overrideMeta.content !== desiredThemeColor) {
        overrideMeta.content = desiredThemeColor;
      }
    } else {
      const nextMeta = document.createElement('meta');
      nextMeta.name = 'theme-color';
      nextMeta.content = desiredThemeColor;
      const firstThemeColorMeta = document.head.querySelector<HTMLMetaElement>(
        'meta[name="theme-color"]',
      );
      if (firstThemeColorMeta) {
        firstThemeColorMeta.before(nextMeta);
      } else {
        document.head.append(nextMeta);
      }
    }
  } else if (overrideMeta) {
    overrideMeta.remove();
  }
}

/** Following a link inside the site is a step along the trail. */
function stepOnLink(e: MouseEvent): void {
  const link = (e.target as Element | null)?.closest?.('a[href]');
  if (!link || (link as HTMLAnchorElement).origin !== window.location.origin) return;
  play('step', {pan: panOf(e.clientX)});
}

export default function Root({children}: {children: ReactNode}): ReactNode {
  useEffect(() => {
    if (typeof document === 'undefined' || typeof MutationObserver === 'undefined') {
      return undefined;
    }

    syncHeadThemeMeta();

    const observer = new MutationObserver(syncHeadThemeMeta);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-theme', 'data-theme-choice'],
    });

    return () => {
      observer.disconnect();
    };
  }, []);

  useEffect(() => {
    document.addEventListener('click', stepOnLink);
    return () => document.removeEventListener('click', stepOnLink);
  }, []);

  return (
    <div className="sp-sheet-root">
      <div className="sp-scroll-progress" aria-hidden="true" />
      {children}
    </div>
  );
}
