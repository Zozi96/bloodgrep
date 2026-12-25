import {useEffect, useState, type RefObject} from 'react';

export function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  );
}

/** True from the first time the element scrolls into view. Never resets. */
export function useSeen(ref: RefObject<Element | null>, threshold = 0.35): boolean {
  const [seen, setSeen] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el || seen) return undefined;
    if (typeof IntersectionObserver === 'undefined') {
      setSeen(true);
      return undefined;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) setSeen(true);
      },
      {threshold},
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref, seen, threshold]);

  return seen;
}

/** What inks in on a docs page. Prose never waits: only marks around it do. */
const INKED = [
  '.theme-doc-markdown h2',
  '.theme-doc-markdown .rtTable',
  '.theme-doc-markdown .alert',
  '.theme-doc-markdown .archStep',
  '.theme-doc-markdown .sp-stamp',
].join(',');

/**
 * Marks elements below the fold `data-ink="wait"`, then `data-ink="in"` once,
 * when they scroll into view. The CSS plays the rest.
 *
 * One observer per page and no scroll-linked animation: nothing runs while the
 * page scrolls, and Firefox, which has no scroll timelines, gets the same motion.
 */
export function useInkIn(root: RefObject<Element | null>, page: string): void {
  useEffect(() => {
    const el = root.current;
    if (
      !el ||
      typeof IntersectionObserver === 'undefined' ||
      prefersReducedMotion()
    ) {
      return undefined;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        for (const {target, isIntersecting, boundingClientRect: box} of entries) {
          if (target.getAttribute('data-ink') === 'wait') {
            if (!isIntersecting) continue;
            target.setAttribute('data-ink', 'in');
            observer.unobserve(target);
          } else if (box.top > window.innerHeight) {
            target.setAttribute('data-ink', 'wait');
          } else {
            // On screen or above it already: hiding it now would be a flash.
            observer.unobserve(target);
          }
        }
      },
      {rootMargin: '0px 0px -8% 0px'},
    );
    el.querySelectorAll(INKED).forEach((mark) => observer.observe(mark));
    return () => observer.disconnect();
  }, [root, page]);
}
