import {useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import {OutArrow} from './BloodPrimitives';
import styles from './InstallStrip.module.css';

type TabKey = 'terminal' | 'agent' | 'source';

type InstallTab = {
  id: TabKey;
  label: string;
  copyText: string;
  ariaLabel: string;
  render: () => ReactNode;
};

const INSTALL_TABS: readonly InstallTab[] = [
  {
    id: 'terminal',
    label: 'terminal',
    copyText:
      "curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh",
    ariaLabel: 'Copy the terminal install command for spoor',
    render: () => (
      <span className={styles.cmdLine}>
        <span className={styles.prompt}>$ </span>
        <span className={styles.cmdTool}>curl</span>{' '}
        <span className={styles.cmdFlag}>--proto</span>{' '}
        <span className={styles.cmdStr}>&apos;=https&apos;</span>{' '}
        <span className={styles.cmdFlag}>--tlsv1.2 -fsSL</span>{' '}
        <span className={styles.cmdUrl}>
          https://raw.githubusercontent.com/<wbr />
          Zozi96/<wbr />
          spoor/<wbr />
          main/<wbr />
          install.sh
        </span>{' '}
        <span className={styles.cmdOp}>|</span>{' '}
        <span className={styles.cmdTool}>sh</span>
      </span>
    ),
  },
  {
    id: 'agent',
    label: 'agent',
    copyText:
      'Install spoor from https://github.com/Zozi96/spoor and run spoor setup && spoor doctor',
    ariaLabel: 'Copy the setup prompt for a coding agent',
    render: () => (
      <span className={styles.cmdLine}>
        <span className={styles.prompt}>&gt; </span>
        Install <span className={styles.cmdBlood}>spoor</span> from{' '}
        <span className={styles.cmdUrl}>
          https://github.com/<wbr />
          Zozi96/<wbr />
          spoor
        </span>{' '}
        and run <span className={styles.cmdBlood}>spoor</span> setup{' '}
        <span className={styles.cmdOp}>&amp;&amp;</span>{' '}
        <span className={styles.cmdBlood}>spoor</span> doctor
      </span>
    ),
  },
  {
    id: 'source',
    label: 'from source',
    copyText:
      'git clone https://github.com/Zozi96/spoor.git && cd spoor\nblood pkg fetch && ./build.sh',
    ariaLabel: 'Copy the build-from-source commands for spoor',
    render: () => (
      <>
        <span className={styles.cmdLine}>
          <span className={styles.prompt}>$ </span>
          <span className={styles.cmdTool}>git</span> clone{' '}
          <span className={styles.cmdUrl}>
            https://github.com/<wbr />
            Zozi96/<wbr />
            spoor.git
          </span>{' '}
          <span className={styles.cmdOp}>&amp;&amp;</span>{' '}
          <span className={styles.cmdTool}>cd</span> spoor
        </span>
        <span className={styles.cmdLine}>
          <span className={styles.prompt}>$ </span>
          <span className={styles.cmdBlood}>blood</span> pkg fetch{' '}
          <span className={styles.cmdOp}>&amp;&amp;</span>{' '}
          <span className={styles.cmdBlood}>./build.sh</span>
        </span>
      </>
    ),
  },
];

export function InstallStrip({className}: {className?: string}) {
  const baseId = useId();
  const [active, setActive] = useState<TabKey>('terminal');
  const [copiedId, setCopiedId] = useState<TabKey | null>(null);
  const [copyStatus, setCopyStatus] = useState('');
  const tabRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
    };
  }, []);

  const handleCopy = async (tab: InstallTab) => {
    let ok = false;
    if (typeof navigator !== 'undefined' && navigator.clipboard?.writeText) {
      try {
        await navigator.clipboard.writeText(tab.copyText);
        ok = true;
      } catch {
        ok = false;
      }
    }
    if (!ok && typeof document !== 'undefined') {
      try {
        const area = document.createElement('textarea');
        area.value = tab.copyText;
        area.setAttribute('readonly', '');
        area.style.position = 'fixed';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        ok = document.execCommand('copy');
        document.body.removeChild(area);
      } catch {
        ok = false;
      }
    }

    if (ok) {
      setCopiedId(tab.id);
      setCopyStatus(`Copied ${tab.label} command to clipboard.`);
      if (timerRef.current !== null) {
        window.clearTimeout(timerRef.current);
      }
      timerRef.current = window.setTimeout(() => {
        setCopiedId(null);
      }, 1800);
    } else {
      setCopyStatus('Copy unavailable — select and copy manually.');
    }
  };

  const handleTabKeyDown = (e: KeyboardEvent<HTMLButtonElement>, idx: number) => {
    const count = INSTALL_TABS.length;
    let next = -1;
    if (e.key === 'ArrowRight') next = (idx + 1) % count;
    else if (e.key === 'ArrowLeft') next = (idx - 1 + count) % count;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = count - 1;
    if (next < 0) return;
    e.preventDefault();
    const target = INSTALL_TABS[next];
    if (!target) return;
    setActive(target.id);
    tabRefs.current[next]?.focus();
  };

  const currentTab =
    INSTALL_TABS.find((t) => t.id === active) ?? INSTALL_TABS[0]!;

  return (
    <div className={clsx(styles.wrap, className)}>
      <div className={styles.bar}>
        <div
          className={styles.tabs}
          role="tablist"
          aria-label="Install method">
          {INSTALL_TABS.map((tab, idx) => {
            const selected = tab.id === active;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  tabRefs.current[idx] = el;
                }}
                type="button"
                role="tab"
                id={`${baseId}-tab-${tab.id}`}
                aria-selected={selected}
                tabIndex={selected ? 0 : -1}
                className={styles.tab}
                onClick={() => setActive(tab.id)}
                onKeyDown={(e) => handleTabKeyDown(e, idx)}>
                {tab.label}
              </button>
            );
          })}
        </div>
        <span className={styles.barHint}>prebuilt · sha256 verified</span>
      </div>

      <div
        role="tabpanel"
        id={`${baseId}-panel-${currentTab.id}`}
        aria-labelledby={`${baseId}-tab-${currentTab.id}`}
        tabIndex={0}
        className={styles.panel}>
        <button
          type="button"
          className={styles.commandBox}
          aria-label={currentTab.ariaLabel}
          onClick={() => void handleCopy(currentTab)}>
          <span className={styles.lines}>{currentTab.render()}</span>
          <span
            className={clsx(
              styles.copySlot,
              copiedId === currentTab.id && styles.copyDone,
            )}
            aria-hidden="true">
            {copiedId === currentTab.id ? (
              <span className={styles.copiedStamp}>COPIED</span>
            ) : (
              <span className={styles.copyLabel}>copy</span>
            )}
          </span>
        </button>
      </div>

      <span className="visually-hidden" aria-live="polite">
        {copyStatus}
      </span>

      <div className={styles.metaRow}>
        <span className={styles.meta}>
          v0.2.0 · MIT · Blood 0.0.22 · Linux x64/arm64 &amp; macOS arm64
        </span>
        <span className={styles.links}>
          <Link to="/docs/install">
            Install guide <span aria-hidden="true">→</span>
          </Link>
          <a
            href="https://github.com/Zozi96/spoor"
            target="_blank"
            rel="noopener noreferrer">
            GitHub <OutArrow />
          </a>
        </span>
      </div>
    </div>
  );
}
