import {useCallback, useRef, type ReactNode} from 'react';
import clsx from 'clsx';
import {useCodeBlockContext} from '@docusaurus/theme-common/internal';
import Container from '@theme/CodeBlock/Container';
import Title from '@theme/CodeBlock/Title';
import Content from '@theme/CodeBlock/Content';
import type {Props} from '@theme/CodeBlock/Layout';
import {CopyControl} from '@site/src/components/CopyControl';
import {prefersReducedMotion} from '@site/src/lib/motion';
import styles from './styles.module.css';

const SHELL = new Set(['sh', 'bash', 'shell', 'zsh', 'console']);

const LANGUAGE_NAMES: Record<string, string> = {
  blood: 'Blood',
  json: 'JSON',
  toml: 'TOML',
  text: 'Output',
};

function languageName(language: string): string {
  if (SHELL.has(language)) return 'Terminal';
  return LANGUAGE_NAMES[language] ?? language;
}

function WrapToggle(): ReactNode {
  const {wordWrap} = useCodeBlockContext();
  if (!wordWrap.isEnabled && !wordWrap.isCodeScrollable) return null;
  return (
    <button
      type="button"
      className={clsx('clean-btn', styles.wrap)}
      aria-pressed={wordWrap.isEnabled}
      onClick={() => wordWrap.toggle()}>
      <svg viewBox="0 0 16 16" aria-hidden="true">
        <path d="M2 3.5h12M2 12.5h4" />
        <path className={styles.wrapTurn} d="M2 8h9.5a2.25 2.25 0 0 1 0 4.5H9M10.8 10.6 8.9 12.5l1.9 1.9" />
      </svg>
      Wrap
    </button>
  );
}

/**
 * Two layouts instead of the stock floating buttons:
 * - a one-line shell command is a single row: prompt, command, copy. It wraps,
 *   so a long command is readable whole on a phone.
 * - anything longer gets a slim header naming what it is.
 */
export default function CodeBlockLayout({className}: Props): ReactNode {
  const {metadata} = useCodeBlockContext();
  const bodyRef = useRef<HTMLDivElement>(null);
  const {code, language, title} = metadata;

  const isCommand =
    SHELL.has(language) && !title && !code.trim().includes('\n');

  const sweep = useCallback(() => {
    const el = bodyRef.current;
    if (!el || prefersReducedMotion()) return;
    el.removeAttribute('data-sweep');
    // Restart the CSS animation when copy is pressed twice in a row.
    void el.offsetWidth;
    el.setAttribute('data-sweep', '');
  }, []);

  const copy = (
    <CopyControl
      text={code}
      label={copyLabel(language)}
      onCopied={sweep}
      compact={isCommand}
    />
  );

  return (
    <Container
      as="div"
      className={clsx(
        className,
        metadata.className,
        styles.block,
        isCommand ? styles.command : styles.listing,
      )}>
      {isCommand ? null : (
        <div className={styles.head}>
          <span className={styles.name}>
            {title ? <Title>{title}</Title> : languageName(language)}
          </span>
          <WrapToggle />
          {copy}
        </div>
      )}
      <div
        ref={bodyRef}
        className={styles.body}
        onAnimationEnd={(e) => {
          if (e.target === e.currentTarget) {
            e.currentTarget.removeAttribute('data-sweep');
          }
        }}>
        <Content />
      </div>
      {isCommand ? copy : null}
    </Container>
  );
}

function copyLabel(language: string): string {
  return SHELL.has(language) ? 'Copy command' : 'Copy code';
}
