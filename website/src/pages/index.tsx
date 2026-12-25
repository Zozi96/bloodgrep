import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import {
  BloodDrips,
  OutArrow,
  SpoorPaw,
  TrackLine,
} from '@site/src/components/BloodPrimitives';
import {HeroScene} from '@site/src/components/HeroScene';
import {InkLink} from '@site/src/components/InkLink';
import {InstallStrip} from '@site/src/components/InstallStrip';
import headline from '@generated/benchmarks/default/headline.json';
import {BenchmarkChart} from '@site/src/components/BenchmarkChart';
import {BloodAnatomy} from '@site/src/components/BloodAnatomy';
import {Mechanisms} from '@site/src/components/Mechanisms';

import styles from './index.module.css';

function Hero() {
  return (
    <header className={styles.hero}>
      <h1 className={styles.heroTitle}>
        <span className={styles.titleLine}>
          <span>Code search</span>
        </span>{' '}
        <span className={styles.titleLine}>
          <span>your agent</span>
        </span>{' '}
        <span className={clsx(styles.titleLine, styles.titleLast)}>
          <span>can</span> <em>afford</em>
        </span>
      </h1>

      <div className={styles.heroCopy}>
        <p className={styles.heroLead}>
          spoor indexes your repo once, answers from a resident daemon in{' '}
          <a href="#benchmarks">milliseconds</a>, and cuts every reply to a hard{' '}
          <a href="#architecture">token budget</a> before it reaches the context
          window.
        </p>
        <InstallStrip />
        <p className={styles.heroWarning}>
          Pre-alpha foundations, stated upfront: pinned to{' '}
          <a href="#forged-in-blood">Blood</a> 0.0.23, reads code as text, no AST or
          PCRE. <Link to="/docs/limits">Status and limits</Link>
        </p>
      </div>

      <HeroScene
        fieldClassName={styles.heroField}
        terminalClassName={styles.heroTerminal}
      />
    </header>
  );
}

const agents = [
  {name: 'Claude Code', summary: 'MCP, hooks, skill, rules'},
  {name: 'Antigravity', summary: 'Plugin, hooks, skill, rules'},
  {name: 'Codex', summary: 'MCP, hooks, AGENTS.md'},
  {name: 'OpenCode', summary: 'JS plugin, MCP V1/V2'},
  {name: 'Grok Build', summary: 'TUI and desktop, hooks'},
  {name: 'Hermes Agent', summary: 'Python plugin, MCP, skill'},
];

const manualLinks = [
  {title: 'Install', sub: 'Prebuilt binary, checksums, source build', to: '/docs/install'},
  {title: 'Commands', sub: 'Flags, defaults and exit codes', to: '/docs/commands'},
  {title: 'MCP server', sub: 'Seven tools, session memory, timeouts', to: '/docs/mcp'},
  {title: 'How it works', sub: 'Index segments, daemon and budget', to: '/docs/how-it-works'},
  {title: 'Glossary', sub: 'What each term means here', to: '/docs/glossary'},
];

function BandHead({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}): ReactNode {
  return (
    <div className={styles.bandHead}>
      <h2>{title}</h2>
      <div className={styles.bandCopy}>{children}</div>
    </div>
  );
}

export default function Home(): ReactNode {
  return (
    <Layout
      title="Indexed code search for agents"
      description="spoor is indexed code search built for coding agents, written in Blood. Mmap trigram index, global daemon, token-budgeted output, 7-tool MCP server.">
      <Hero />
      <main>
        <section id="benchmarks" className={styles.band}>
          <BandHead title="Measured, not promised">
            <p>
              Both bars leave the line together. The red one stops when spoor has
              its answer; the hatching is how long you would still be waiting.
            </p>
          </BandHead>
          <BenchmarkChart runs={headline} showDetailsLink />
        </section>

        <TrackLine />

        <section id="architecture" className={styles.band}>
          <BandHead title="Facts, never verdicts">
            <p>
              Agents search constantly and pay twice: in wall-clock time when
              every query re-scans the tree, and in context when output arrives
              unbounded. spoor attacks both.{' '}
              <Link to="/docs/how-it-works">How it works</Link>
            </p>
          </BandHead>
          <Mechanisms />
        </section>

        <section
          id="forged-in-blood"
          className={clsx(styles.band, styles.bloodBand)}>
          <BandHead title="Forged in Blood">
            <p>
              Written entirely in Anomaly&apos;s{' '}
              <a
                href="https://github.com/anomalyco/blood"
                target="_blank"
                rel="noopener noreferrer">
                Blood
              </a>{' '}
              language, pinned at 0.0.23: typed effects, compile-time ownership
              with no garbage collector, and native binaries.{' '}
              <a
                href="https://blood-lang.org/"
                target="_blank"
                rel="noopener noreferrer">
                blood-lang.org <OutArrow />
              </a>
            </p>
          </BandHead>
          <BloodAnatomy />
          <BloodDrips />
        </section>

        <section
          id="integrations"
          className={clsx(styles.band, styles.afterDrips)}>
          <BandHead title="Native in your agent">
            <p>
              Hooks send compatible grep calls to the index, session start warms
              the daemon, and <code>spoor doctor</code> checks the binary, daemon
              and configs. Reversible at any time.
            </p>
          </BandHead>
          <ul className={styles.agentGrid}>
            {agents.map((a) => (
              <li key={a.name}>
                <InkLink className={styles.agentCell} to="/docs/integrations">
                  <span className={styles.agentName}>{a.name}</span>
                  <span className={styles.agentSummary}>{a.summary}</span>
                  <SpoorPaw className={styles.agentPaw} />
                </InkLink>
              </li>
            ))}
          </ul>
        </section>

        <TrackLine reverse />

        <section
          className={clsx(styles.band, styles.manualBand)}
          aria-labelledby="field-manual">
          <h2 id="field-manual">Field manual</h2>
          <ul className={styles.manualList}>
            {manualLinks.map((entry) => (
              <li key={entry.to}>
                <InkLink className={styles.manualLink} to={entry.to}>
                  <span className={styles.manualName}>{entry.title}</span>
                  <span className={styles.manualSub}>{entry.sub}</span>
                </InkLink>
              </li>
            ))}
          </ul>
        </section>
      </main>
    </Layout>
  );
}
