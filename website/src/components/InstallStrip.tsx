import {useId, useRef, useState, type ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import {prefersReducedMotion} from '@site/src/lib/motion';
import {OutArrow} from './BloodPrimitives';
import {CopyControl} from './CopyControl';
import {InkTabs} from './InkTabs';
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
    label: 'Terminal',
    copyText:
      "curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/spoor/main/install.sh | sh",
    ariaLabel: 'Copy the terminal install command for spoor',
    render: () => (
      <span className={styles.cmdLine}>
        <span className={styles.prompt}>$ </span>
        <span className={styles.cmdTool}>curl</span>{' '}
        <span className={styles.cmdFlag}>--proto</span>{' '}
        <span className={styles.cmdStr}>&apos;=https&apos;</span>{' '}
        <span className={styles.cmdFlag}>--tlsv1.2</span>{' '}
        <span className={styles.cmdFlag}>-fsSL</span>{' '}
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
    label: 'Ask your agent',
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
    label: 'From source',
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
  const linesRef = useRef<HTMLDivElement>(null);

  const currentTab =
    INSTALL_TABS.find((t) => t.id === active) ?? INSTALL_TABS[0]!;

  const sweep = () => {
    const el = linesRef.current;
    if (!el || prefersReducedMotion()) return;
    el.removeAttribute('data-sweep');
    // Restart the CSS animation when copy is pressed twice in a row.
    void el.offsetWidth;
    el.setAttribute('data-sweep', '');
  };

  return (
    <div className={clsx(styles.wrap, className)}>
      <InkTabs
        tabs={INSTALL_TABS}
        active={active}
        onChange={setActive}
        label="Install method"
        idBase={baseId}
      />

      <div
        role="tabpanel"
        id={`${baseId}-panel-${currentTab.id}`}
        aria-labelledby={`${baseId}-tab-${currentTab.id}`}
        className={styles.commandBox}>
        <div ref={linesRef} className={styles.lines}>
          <div key={currentTab.id} className={styles.linesIn}>
            {currentTab.render()}
          </div>
        </div>
        <CopyControl
          text={currentTab.copyText}
          label={currentTab.ariaLabel}
          onCopied={sweep}
          compact
        />
      </div>

      <div className={styles.metaRow}>
        <span>MIT licensed. Linux x64/arm64 and macOS arm64, SHA-256 verified.</span>
        <span className={styles.links}>
          <Link to="/docs/install">Install guide</Link>
          <a
            href="https://github.com/Zozi96/spoor"
            target="_blank"
            rel="noopener noreferrer">
            GitHub<OutArrow />
          </a>
        </span>
      </div>
    </div>
  );
}
