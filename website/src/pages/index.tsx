import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import {
  BloodDrips,
  BloodStamp,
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
import {BudgetLab} from '@site/src/components/BudgetLab';
import {DaemonLab} from '@site/src/components/DaemonLab';
import {GroundPrint} from '@site/src/components/GroundPrint';
import {QueryLab} from '@site/src/components/QueryLab';
import {ToolsLab} from '@site/src/components/ToolsLab';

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
          spoor <BloodStamp href="#architecture">indexes your repo once</BloodStamp>, answers
          from a <BloodStamp href="#daemon">resident daemon</BloodStamp> in{' '}
          <BloodStamp href="#benchmarks">milliseconds</BloodStamp>, and cuts every
          reply to a <BloodStamp href="#budget">hard token budget</BloodStamp> before
          it reaches the context window.
        </p>
        <p className={styles.heroWarning}>
          <b>early pre-alpha.</b> built with <a href="#forged-in-blood">Blood</a>{' '}
          (pre-alpha). reads code as text, no AST or PCRE.{' '}
          <Link to="/docs/limits">status and limits</Link>
        </p>
        <InstallStrip />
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
  {title: 'Changelog', sub: 'What changed in each release', to: '/docs/changelog'},
];

/** A section: its name and a few words in the rail, what it shows beside them. */
function Band({
  id,
  title,
  about,
  className,
  children,
}: {
  id: string;
  title: string;
  about?: ReactNode;
  className?: string;
  children: ReactNode;
}): ReactNode {
  return (
    <section
      id={id}
      className={clsx(styles.band, className)}
      aria-labelledby={`${id}-title`}>
      <div className={styles.rail}>
        <h2 id={`${id}-title`}>{title}</h2>
        {about}
      </div>
      <div className={styles.stage}>{children}</div>
    </section>
  );
}

export default function Home(): ReactNode {
  return (
    <Layout
      title="Indexed code search for agents"
      description="spoor is indexed code search built for coding agents, written in Blood. Mmap trigram index, global daemon, token-budgeted output, 7-tool MCP server.">
      <Hero />
      <main>
        <Band
          id="benchmarks"
          title="Measured, not promised"
          about={
            <p>
              both bars leave the line together. the red one stops when spoor has its
              answer; the hatching is how long you would still be waiting.
            </p>
          }>
          <BenchmarkChart runs={headline} showDetailsLink />
        </Band>

        <Band
          id="architecture"
          title="Facts, never verdicts"
          about={
            <>
              <p>
                a query is cut into three-byte pieces that look up files in a
                memory-mapped index.
              </p>
              <p>
                the index only nominates. every match is verified in the live file, so a
                stale index can over-include but never hides a hit.
              </p>
              <p>
                <Link to="/docs/how-it-works">how it works</Link>
              </p>
            </>
          }>
          <QueryLab />
        </Band>

        <Band
          id="daemon"
          title="One resident daemon"
          about={
            <p>
              it serves every repo you have over authenticated loopback TCP. watch
              events drain synchronously at query time, keeping results fresh.
            </p>
          }>
          <DaemonLab />
        </Band>

        <Band
          id="budget"
          title="Output that fits"
          about={
            <p>
              a hard token budget, measured on the rendered output at 4 bytes per token.
              what does not fit is counted, never dropped in silence.
            </p>
          }>
          <BudgetLab />
        </Band>

        <Band
          id="tools"
          title="Seven MCP tools"
          about={
            <p>
              one command wires the server and the native integrations for six agents,
              offline: <code>spoor setup</code>.
            </p>
          }>
          <ToolsLab />
        </Band>

        <Band
          id="forged-in-blood"
          title="Forged in Blood"
          className={styles.bloodBand}
          about={
            <>
              <p>
                written entirely in Anomaly&apos;s{' '}
                <a
                  href="https://github.com/anomalyco/blood"
                  target="_blank"
                  rel="noopener noreferrer">
                  Blood
                </a>
                : typed effects, compile-time ownership with no garbage
                collector, and native binaries.
              </p>
              <p>
                <a
                  href="https://blood-lang.org/"
                  target="_blank"
                  rel="noopener noreferrer">
                  blood-lang.org<OutArrow />
                </a>
              </p>
            </>
          }>
          <BloodAnatomy />
          <BloodDrips />
        </Band>

        <Band
          id="integrations"
          title="Native in your agent"
          className={styles.afterDrips}
          about={
            <p>
              hooks send compatible grep calls to the index, session start warms the
              daemon, and <code>spoor doctor</code> checks the binary, daemon and
              configs. reversible at any time.
            </p>
          }>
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
        </Band>

        <Band
          id="the-name"
          title="The name"
          about={
            <p>
              a tracker reads the ground instead of walking the whole forest. so does an
              index.
            </p>
          }>
          <GroundPrint />
        </Band>

        <TrackLine />

        <Band id="field-manual" title="Field manual">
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
        </Band>
      </main>
    </Layout>
  );
}
