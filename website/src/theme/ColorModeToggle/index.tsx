import React, {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from 'react';
import {flushSync} from 'react-dom';
import clsx from 'clsx';
import useIsBrowser from '@docusaurus/useIsBrowser';
import {translate} from '@docusaurus/Translate';
import type {ColorMode} from '@docusaurus/theme-common';
import type {Props} from '@theme/ColorModeToggle';
import {prefersReducedMotion} from '@site/src/lib/motion';
import {play} from '@site/src/lib/sound';
import styles from './styles.module.css';

type ThemeChoice = ColorMode | null;

interface ThemeOption {
  readonly value: ThemeChoice;
  readonly key: 'system' | 'light' | 'dark';
  readonly className: string;
}

const ALL_OPTIONS: readonly ThemeOption[] = [
  {value: null, key: 'system', className: styles.optionSystem},
  {value: 'light', key: 'light', className: styles.optionLight},
  {value: 'dark', key: 'dark', className: styles.optionDark},
];

const BINARY_OPTIONS: readonly ThemeOption[] = [
  {value: 'light', key: 'light', className: styles.optionLight},
  {value: 'dark', key: 'dark', className: styles.optionDark},
];

function IconSystem(): ReactNode {
  return (
    <svg
      className={styles.icon}
      viewBox="0 0 16 16"
      width="16"
      height="16"
      fill="none"
      aria-hidden="true"
      focusable="false">
      <rect
        x="1.5"
        y="2.5"
        width="13"
        height="9"
        rx="1"
        stroke="currentColor"
        strokeWidth="1.4"
      />
      <path d="M8 2.5h5.5a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H8z" fill="currentColor" />
      <path
        d="M8 11.5v2.5M5 14h6"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="square"
      />
    </svg>
  );
}

function IconLight(): ReactNode {
  return (
    <svg
      className={styles.icon}
      viewBox="0 0 16 16"
      width="16"
      height="16"
      fill="none"
      aria-hidden="true"
      focusable="false">
      <circle cx="8" cy="8" r="3" stroke="currentColor" strokeWidth="1.4" />
      <path
        d="M8 1.5v1.6M8 12.9v1.6M1.5 8h1.6M12.9 8h1.6M3.4 3.4l1.15 1.15M11.45 11.45l1.15 1.15M12.6 3.4l-1.15 1.15M4.55 11.45l-1.15 1.15"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinecap="square"
      />
    </svg>
  );
}

function IconDark(): ReactNode {
  return (
    <svg
      className={styles.icon}
      viewBox="0 0 16 16"
      width="16"
      height="16"
      fill="none"
      aria-hidden="true"
      focusable="false">
      <path
        d="M13.2 9.8A5.5 5.5 0 0 1 6.2 2.8a5.5 5.5 0 1 0 7 7z"
        stroke="currentColor"
        strokeWidth="1.4"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function renderOptionIcon(key: ThemeOption['key']): ReactNode {
  switch (key) {
    case 'system':
      return <IconSystem />;
    case 'light':
      return <IconLight />;
    case 'dark':
      return <IconDark />;
  }
}

function getVisibleLabel(key: ThemeOption['key']): string {
  switch (key) {
    case 'system':
      return translate({
        id: 'theme.colorToggle.option.system',
        message: 'System',
        description: 'Short label for system color mode option',
      });
    case 'light':
      return translate({
        id: 'theme.colorToggle.option.light',
        message: 'Light',
        description: 'Short label for light color mode option',
      });
    case 'dark':
      return translate({
        id: 'theme.colorToggle.option.dark',
        message: 'Dark',
        description: 'Short label for dark color mode option',
      });
  }
}

function getAccessibleLabel(
  key: ThemeOption['key'],
  systemScheme: ColorMode | null,
): string {
  if (key === 'system') {
    if (systemScheme === 'dark') {
      return translate({
        id: 'theme.colorToggle.option.system.currentlyDark',
        message: 'System (currently dark)',
        description:
          'Accessible label for system color mode when OS preference is dark',
      });
    }
    if (systemScheme === 'light') {
      return translate({
        id: 'theme.colorToggle.option.system.currentlyLight',
        message: 'System (currently light)',
        description:
          'Accessible label for system color mode when OS preference is light',
      });
    }
  }
  return getVisibleLabel(key);
}

/**
 * Apply a theme change behind a circle of the new sheet growing out of the
 * button. Falls back to an instant change where view transitions are missing,
 * motion is reduced, or the page would look the same afterwards.
 */
function spreadInk(origin: HTMLElement, apply: () => void, repaints: boolean): void {
  if (
    !repaints ||
    typeof document.startViewTransition !== 'function' ||
    prefersReducedMotion()
  ) {
    apply();
    return;
  }

  const root = document.documentElement;
  const box = origin.getBoundingClientRect();
  const x = box.left + box.width / 2;
  const y = box.top + box.height / 2;
  const radius = Math.hypot(
    Math.max(x, window.innerWidth - x),
    Math.max(y, window.innerHeight - y),
  );
  root.style.setProperty('--sp-ink-x', `${x}px`);
  root.style.setProperty('--sp-ink-y', `${y}px`);
  root.style.setProperty('--sp-ink-r', `${radius}px`);
  root.setAttribute('data-ink-spread', '');

  const transition = document.startViewTransition(() => {
    flushSync(apply);
  });
  const clean = () => root.removeAttribute('data-ink-spread');
  transition.finished.then(clean, clean);
}

function ColorModeToggle({
  className,
  buttonClassName,
  respectPrefersColorScheme,
  value,
  onChange,
}: Props): ReactNode {
  const isBrowser = useIsBrowser();
  const [systemScheme, setSystemScheme] = useState<ColorMode | null>(null);
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);

  useEffect(() => {
    if (
      typeof window === 'undefined' ||
      typeof window.matchMedia !== 'function'
    ) {
      return undefined;
    }

    const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
    const syncSystemScheme = () => {
      setSystemScheme(mediaQuery.matches ? 'dark' : 'light');
    };

    syncSystemScheme();
    mediaQuery.addEventListener('change', syncSystemScheme);
    return () => {
      mediaQuery.removeEventListener('change', syncSystemScheme);
    };
  }, []);

  const options = respectPrefersColorScheme ? ALL_OPTIONS : BINARY_OPTIONS;
  const activeIndex = options.findIndex((option) => option.value === value);
  const tabbableIndex = activeIndex >= 0 ? activeIndex : 0;

  const choose = (next: ThemeChoice, origin: HTMLElement) => {
    const shown = document.documentElement.getAttribute('data-theme');
    const changes = (next ?? systemScheme) !== shown;
    play(changes ? 'soak' : 'twig', {pan: 0.4});
    spreadInk(origin, () => onChange(next), changes);
  };

  const handleKeyDown = (
    event: KeyboardEvent<HTMLButtonElement>,
    currentIndex: number,
  ) => {
    if (!isBrowser) {
      return;
    }

    let nextIndex: number | null = null;
    switch (event.key) {
      case 'ArrowRight':
      case 'ArrowDown':
        nextIndex = (currentIndex + 1) % options.length;
        break;
      case 'ArrowLeft':
      case 'ArrowUp':
        nextIndex = (currentIndex - 1 + options.length) % options.length;
        break;
      case 'Home':
        nextIndex = 0;
        break;
      case 'End':
        nextIndex = options.length - 1;
        break;
      default:
        return;
    }

    event.preventDefault();
    const nextOption = options[nextIndex];
    if (nextOption) {
      choose(nextOption.value, event.currentTarget);
      buttonRefs.current[nextIndex]?.focus();
    }
  };

  return (
    <div className={clsx(styles.wrapper, className)}>
      <div
        className={styles.group}
        role="radiogroup"
        aria-label={translate({
          id: 'theme.colorToggle.ariaLabel',
          message: 'Color theme',
          description: 'The ARIA label for the color theme radiogroup',
        })}>
        {options.map((option, index) => {
          const isSelected = value === option.value;
          const accessibleLabel = getAccessibleLabel(option.key, systemScheme);

          return (
            <button
              key={option.key}
              ref={(node) => {
                buttonRefs.current[index] = node;
              }}
              type="button"
              role="radio"
              aria-checked={isSelected}
              aria-label={accessibleLabel}
              title={accessibleLabel}
              tabIndex={isBrowser ? (index === tabbableIndex ? 0 : -1) : index === 0 ? 0 : -1}
              disabled={!isBrowser}
              className={clsx(
                styles.option,
                option.className,
                buttonClassName,
              )}
              onClick={(event) => choose(option.value, event.currentTarget)}
              onKeyDown={(event) => handleKeyDown(event, index)}>
              {renderOptionIcon(option.key)}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export default React.memo(ColorModeToggle);
