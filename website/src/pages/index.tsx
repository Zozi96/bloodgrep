import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import {
  BloodStamp,
  OutArrow,
  PawTrail,
  SpoorLockup,
} from '@site/src/components/BloodPrimitives';
import {InstallStrip} from '@site/src/components/InstallStrip';
import {BenchmarkChart} from '@site/src/components/BenchmarkChart';
import {BloodAnatomy} from '@site/src/components/BloodAnatomy';

import styles from './index.module.css';

function Hero() {
  return (
    <header className={styles.hero}>
      <PawTrail className={styles.heroTrail} />
      <div className={styles.heroInner}>
        <div className={styles.heroGrid}>
          <div className={styles.heroCopy}>
            <SpoorLockup />
            <h1 className={styles.heroTitle}>
              Code search your agent can <em>afford</em>.
            </h1>
            <p className={styles.heroLead}>
              spoor is indexed code search for coding agents, written in{' '}
              <BloodStamp href="#forged-in-blood" cut={1}>
                BLOOD
              </BloodStamp>
              . An mmap trigram index and resident daemon answer queries in{' '}
              <BloodStamp href="#benchmarks" cut={2}>
                MILLISECONDS
              </BloodStamp>
              , shaped to a hard{' '}
              <BloodStamp href="#architecture" cut={3}>
                TOKEN BUDGET
              </BloodStamp>{' '}
              before reaching the context window.
            </p>
            <p className={styles.heroWarning}>
              <strong>Pre-alpha foundations, stated upfront.</strong> Blood
              0.0.22 pin, line-based search, no glob filters:{' '}
              <Link to="/docs/limits">status and limits →</Link>
            </p>
            <InstallStrip />
          </div>

          <div
            className={styles.tracePanel}
            role="img"
            aria-label="Real spoor session on a generated 2,502-file repository: indexing takes 44 milliseconds; a search for refund_handler lists both matching files completely, with a scope line reading 2502 examined, 2 matched. Timings in the index line are milliseconds per phase.">
            <div className={styles.traceBar}>
              <span className={styles.traceDot} aria-hidden="true" />
              <span className={styles.traceTitle}>
                SPOOR TRACE · 2,502 FILES
              </span>
              <span className={styles.traceStamp}>44 MS</span>
            </div>
            {/* One block span per output line so narrow screens get a hanging
                indent on soft-wrapped continuations. &nbsp; keeps number+unit
                pairs together; <wbr /> lets long paths break only at a slash. */}
            <pre className={styles.traceBody}>
              <span className={styles.termLine}>
                <span className={styles.prompt}>$</span>{' '}
                <span className={styles.cmdSpoor}>spoor</span> index
                /tmp/hero/repo
              </span>
              <span className={clsx(styles.termLine, styles.dim)}>
                indexed 2502&nbsp;files, 1770&nbsp;trigrams,
                143991&nbsp;postings
              </span>
              <span className={clsx(styles.termLine, styles.dim)}>
                index: 194603&nbsp;bytes in 44&nbsp;ms (collect+sort&nbsp;11,
                files&nbsp;9, postings&nbsp;0)
              </span>
              <span className={styles.termLine}>
                <span className={styles.prompt}>$</span>{' '}
                <span className={styles.cmdSpoor}>spoor</span> search
                refund_handler /tmp/hero/repo
              </span>
              <span className={clsx(styles.termLine, styles.hit)}>
                /tmp/hero/repo/<wbr />
                src/<wbr />
                payments/<wbr />
                api.py (2&nbsp;matches)
              </span>
              <span className={styles.termMatch}>
                {'  '}L2: from .refunds import refund_handler
              </span>
              <span className={styles.termMatch}>
                {'  '}L5: return refund_handler(req)
              </span>
              <span className={clsx(styles.termLine, styles.hit)}>
                /tmp/hero/repo/<wbr />
                src/<wbr />
                payments/<wbr />
                refunds.py (1&nbsp;matches)
              </span>
              <span className={styles.termMatch}>
                {'  '}L2: def refund_handler(request):
              </span>
              <span className={clsx(styles.termLine, styles.dim)}>
                scope: 2502&nbsp;examined, 2&nbsp;matched
              </span>
            </pre>
            <div className={styles.traceFoot} aria-hidden="true">
              <span>base.bgi: 194 KB</span>
              <span>parity: exact</span>
              <span>budget: bounded</span>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}

const specs = [
  {
    index: '01',
    tag: 'base.bgi + delta.bgi',
    title: 'mmap trigram index',
    body: (
      <>
        Two binary segments memory-mapped in place. The index only nominates
        candidates; every match is verified against live file content, so a
        stale index can over-include but never hides a hit.
      </>
    ),
  },
  {
    index: '02',
    tag: '127.0.0.1 · 256-bit',
    title: 'Resident global daemon',
    body: (
      <>
        One daemon per user serves every repo over authenticated loopback TCP (
        <span className={styles.nobr}>256-bit</span> token, <code>0600</code>{' '}
        discovery file). Watch events drain synchronously at query time for{' '}
        <span className={styles.nobr}>0 ms</span> freshness lag.
      </>
    ),
  },
  {
    index: '03',
    tag: '4 B / token',
    title: 'Token-budgeted output',
    body: (
      <>
        Per-file caps and a hard token budget measured on the rendered output.
        Your agent gets a bounded, predictable chunk in text, <code>-l</code>,
        or stable JSON — never a <span className={styles.nobr}>4,000-line</span>{' '}
        surprise.
      </>
    ),
  },
  {
    index: '04',
    tag: '7 MCP tools · 6 agents',
    title: 'MCP + native integrations',
    body: (
      <>
        An MCP server with <code>search_code</code>, <code>find_symbol</code>,{' '}
        <code>find_references</code>, <code>explore</code>,{' '}
        <code>index_repo</code>, <code>index_status</code> and{' '}
        <code>drop_index</code>, wired offline via <code>spoor setup</code>.
      </>
    ),
  },
];

const agents = [
  {name: 'Claude Code', summary: 'MCP · hooks · skill · rules'},
  {name: 'Antigravity', summary: 'Plugin · hooks · skill · rules'},
  {name: 'Codex', summary: 'MCP · hooks · AGENTS.md'},
  {name: 'OpenCode', summary: 'JS plugin · MCP V1/V2'},
  {name: 'Grok Build', summary: 'TUI + Desktop · hooks'},
  {name: 'Hermes Agent', summary: 'Python plugin · MCP · skill'},
];

const manualLinks = [
  {index: '01', title: 'Install', sub: 'Prebuilt, checksums & source', to: '/docs/install'},
  {index: '02', title: 'Commands', sub: 'Flags, defaults & exit codes', to: '/docs/commands'},
  {index: '03', title: 'MCP Server', sub: '7 tools, memory & timeouts', to: '/docs/mcp'},
  {index: '04', title: 'How it works', sub: 'Segments, daemon & budget', to: '/docs/how-it-works'},
  {index: '05', title: 'Glossary', sub: 'Core domain vocabulary', to: '/docs/glossary'},
];

export default function Home(): ReactNode {
  return (
    <Layout
      title="Indexed code search for agents"
      description="spoor is indexed code search built for coding agents, written in Blood. Mmap trigram index, global daemon, token-budgeted output, 7-tool MCP server.">
      <Hero />
      <main className={styles.main}>
        <section id="benchmarks" className={styles.band}>
          <div className={styles.rail}>
            <span className={styles.bandNum}>01</span>
            <h2 className={styles.bandTitle}>Measured, not promised</h2>
            <p className={styles.bandCopy}>
              Median of 7 runs with 1 warmup, warm cache, <code>-l</code> mode.
              Toggle corpus and rival baseline to inspect every query against
              the saved-time void.
            </p>
            <Link className={styles.railLink} to="/docs/benchmarks">
              Full benchmarks <span aria-hidden="true">→</span>
            </Link>
          </div>
          <div className={styles.stage}>
            <BenchmarkChart showDetailsLink />
          </div>
        </section>

        <section id="architecture" className={styles.band}>
          <div className={styles.rail}>
            <span className={styles.bandNum}>02</span>
            <h2 className={styles.bandTitle}>Facts, never verdicts</h2>
            <p className={styles.bandCopy}>
              Agents search constantly and pay twice: wall-clock time when every
              query re-scans the tree, and context tokens when output arrives
              unbounded. spoor attacks both.
            </p>
            <Link className={styles.railLink} to="/docs/how-it-works">
              How it works <span aria-hidden="true">→</span>
            </Link>
          </div>
          <div className={styles.stage}>
            <div className={styles.specGrid}>
              {specs.map((item) => (
                <article className={styles.specCell} key={item.index}>
                  <div className={styles.specTop}>
                    <span className={styles.specIndex}>{item.index}</span>
                    <span className={styles.specTag}>{item.tag}</span>
                  </div>
                  <h3 className={styles.specTitle}>{item.title}</h3>
                  <p className={styles.specBody}>{item.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="forged-in-blood" className={styles.band}>
          <div className={styles.rail}>
            <span className={styles.bandNum}>03</span>
            <h2 className={styles.bandTitle}>Forged in Blood</h2>
            <p className={styles.bandCopy}>
              spoor is written 100% in Anomaly&apos;s{' '}
              <a
                href="https://github.com/anomalyco/blood"
                target="_blank"
                rel="noopener noreferrer">
                Blood
              </a>{' '}
              language (pinned <code>0.0.22</code>): typed effects, compile-time
              ownership with no garbage collector, native binaries, and zero
              custom C or Rust files.
            </p>
            <div className={styles.railLinks}>
              <a
                className={styles.railLink}
                href="https://blood-lang.org/"
                target="_blank"
                rel="noopener noreferrer">
                blood-lang.org <OutArrow />
              </a>
              <Link className={styles.railLinkMuted} to="/docs/limits">
                Status &amp; limits <span aria-hidden="true">→</span>
              </Link>
            </div>
          </div>
          <div className={styles.stage}>
            <BloodAnatomy />
          </div>
        </section>

        <section id="integrations" className={styles.band}>
          <div className={styles.rail}>
            <span className={styles.bandNum}>04</span>
            <h2 className={styles.bandTitle}>Native in your agent</h2>
            <p className={styles.bandCopy}>
              Hooks redirect compatible grep calls to the index, session-start
              warms the daemon, and <code>spoor doctor</code> verifies the
              binary, daemon, and recorded configs. Idempotent and reversible.
            </p>
            <Link className={styles.railLink} to="/docs/integrations">
              All 6 integrations <span aria-hidden="true">→</span>
            </Link>
          </div>
          <div className={styles.stage}>
            <ul className={styles.agentGrid}>
              {agents.map((a) => (
                <li key={a.name}>
                  <Link className={styles.agentCell} to="/docs/integrations">
                    <div className={styles.agentHead}>
                      <span className={styles.agentName}>{a.name}</span>
                      <span className={styles.agentArrow} aria-hidden="true">
                        →
                      </span>
                    </div>
                    <span className={styles.agentSummary}>{a.summary}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className={styles.manualBand} aria-label="Documentation index">
          <div className={styles.manualHead}>
            <span className={styles.bandNum}>05</span>
            <h2 className={styles.manualTitle}>Field manual</h2>
          </div>
          <ul className={styles.manualGrid}>
            {manualLinks.map((entry) => (
              <li key={entry.to}>
                <Link className={styles.manualLink} to={entry.to}>
                  <span className={styles.manualIndex}>{entry.index}</span>
                  <span className={styles.manualName}>{entry.title}</span>
                  <span className={styles.manualSub}>{entry.sub}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      </main>
    </Layout>
  );
}
