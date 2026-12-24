import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import Layout from '@theme/Layout';
import CodeBlock from '@theme/CodeBlock';
import useBaseUrl from '@docusaurus/useBaseUrl';

import styles from './index.module.css';

function Hero() {
  return (
    <header className={styles.hero}>
      <div className={styles.heroInner}>
        <div className={styles.heroGrid}>
          <div className={styles.heroCopy}>
            <img
              className={styles.wordmark}
              src={useBaseUrl('/img/logo.svg')}
              alt="bloodgrep"
              width={320}
              height={85}
            />
            <h1 className={styles.heroTitle}>
              Code search your agent<br />can <em>afford</em>.
            </h1>
            <p className={styles.heroSub}>
              bloodgrep is indexed code search built for coding agents, written in{' '}
              <a href="https://github.com/anomalyco/blood">Blood</a>. A compact mmap
              trigram index and a resident daemon answer searches in milliseconds,
              and every result is shaped to a token budget before it reaches the
              context window. Pre-alpha foundations, stated upfront:{' '}
              <Link to="/docs/limits">status and limits</Link>.
            </p>
            <div className={styles.buttons}>
              <Link className={styles.btnPrimary} to="/docs/install">
                Install bloodgrep
              </Link>
              <Link className={styles.btnGhost} to="/docs/how-it-works">
                How it works
              </Link>
            </div>
            <p className={styles.heroMeta}>
              v0.2.0 · MIT · Blood 0.0.21 · Linux x64/arm64 &amp; macOS arm64
            </p>
          </div>

          <div
            className={styles.terminal}
            role="img"
            aria-label="Real bloodgrep session on a generated 2,502-file repository: indexing takes 44 milliseconds; a search for refund_handler lists both matching files completely, with a scope line reading 2502 examined, 2 matched. Timings in the index line are milliseconds per phase.">
            <div className={styles.terminalBar}>
              <div className={styles.terminalDots} aria-hidden="true">
                <span />
                <span />
                <span />
              </div>
              <span className={styles.terminalTitle}>bloodgrep — 2,502 files</span>
              <span className={styles.terminalBadge}>44 ms</span>
            </div>
            {/* One block span per output line so narrow screens get a hanging
                indent on soft-wrapped continuations. &nbsp; keeps number+unit
                pairs together; <wbr /> lets long paths break only at a slash. */}
            <pre>
              <span className={styles.termLine}>
                <span className={styles.prompt}>$</span> bloodgrep index /tmp/hero/repo
              </span>
              <span className={clsx(styles.termLine, styles.dim)}>
                indexed 2502&nbsp;files, 1770&nbsp;trigrams, 143991&nbsp;postings
              </span>
              <span className={clsx(styles.termLine, styles.dim)}>
                index: 194603&nbsp;bytes in 44&nbsp;ms (collect+sort&nbsp;11, files&nbsp;9, postings&nbsp;0)
              </span>
              <span className={styles.termLine}>
                <span className={styles.prompt}>$</span> bloodgrep search refund_handler /tmp/hero/repo
              </span>
              <span className={clsx(styles.termLine, styles.hit)}>
                /tmp/hero/repo/<wbr />src/<wbr />payments/<wbr />api.py (2&nbsp;matches)
              </span>
              <span className={styles.termMatch}>
                {'  '}L2: from .refunds import refund_handler
              </span>
              <span className={styles.termMatch}>
                {'  '}L5:     return refund_handler(req)
              </span>
              <span className={clsx(styles.termLine, styles.hit)}>
                /tmp/hero/repo/<wbr />src/<wbr />payments/<wbr />refunds.py (1&nbsp;matches)
              </span>
              <span className={styles.termMatch}>
                {'  '}L2: def refund_handler(request):
              </span>
              <span className={clsx(styles.termLine, styles.dim)}>
                scope: 2502&nbsp;examined, 2&nbsp;matched
              </span>
            </pre>
          </div>
        </div>
      </div>
    </header>
  );
}

const features = [
  {
    index: '01',
    icon: (
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <ellipse cx="12" cy="5" rx="9" ry="3" />
        <path d="M3 5v14c0 1.66 4.03 3 9 3s9-1.34 9-3V5" />
        <path d="M3 12c0 1.66 4.03 3 9 3s9-1.34 9-3" />
      </svg>
    ),
    title: 'mmap trigram index',
    body: <>Two segments, <code>base.bgi</code> + <code>delta.bgi</code>, memory-mapped in place. The index only nominates candidates; every match is verified against live file content, so a stale index can over-include but never hides a hit.</>,
  },
  {
    index: '02',
    icon: (
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z" />
      </svg>
    ),
    title: 'Resident global daemon',
    body: <>One daemon per user serves every repo over authenticated loopback TCP (<span className={styles.nobr}>256-bit</span> token, <code>0600</code> discovery file). Watch events drain synchronously at query time: zero-millisecond freshness lag.</>,
  },
  {
    index: '03',
    icon: (
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M4 6h16" />
        <path d="M4 12h10" />
        <path d="M4 18h13" />
        <path d="M18 11v8" />
        <path d="M15 15h6" />
      </svg>
    ),
    title: 'Token-budgeted output',
    body: <>Per-file caps and a hard token budget measured on the rendered output. Your agent gets a bounded, predictable chunk of context in text, <code>-l</code>, or stable JSON, never a <span className={styles.nobr}>4,000-line</span> surprise.</>,
  },
  {
    index: '04',
    icon: (
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <path d="M12 22v-5" />
        <path d="M9 8V2" />
        <path d="M15 8V2" />
        <path d="M18 8v5a4 4 0 0 1-4 4h-4a4 4 0 0 1-4-4V8Z" />
      </svg>
    ),
    title: 'MCP + 6 native integrations',
    body: <>An MCP server with <code>search_code</code>, <code>index_repo</code>, <code>index_status</code> and <code>drop_index</code>, plus hooks, skills and setup tooling for the agents below. One command wires them all: <code>bloodgrep setup</code>.</>,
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

const stats = [
  {
    num: '1.5×–15.3×',
    label: <>faster than <span className={styles.nobr}>tgrep-serve</span></>,
    body: 'Daemon timings vs the resident tgrep server across five queries on the 51k corpus. Against a plain ripgrep scan of the same tree, the needle query takes 4.6\u00a0ms via the daemon vs 313.9\u00a0ms.',
  },
  {
    num: '22× smaller',
    label: 'index than tgrep',
    body: "6.1\u00a0MB vs 133.9\u00a0MB on the 51k corpus; 7.2\u00a0MB vs 43.0\u00a0MB on Django. Cold builds are 6.4× faster, no-change re-indexes 34.2× faster.",
  },
  {
    num: 'Exact parity',
    label: 'daemon == disk == scan',
    body: 'All three modes return identical result sets on every benchmark query. The index stores facts, never verdicts.',
  },
];

export default function Home(): ReactNode {
  return (
    <Layout
      title="Indexed code search for agents"
      description="bloodgrep is indexed code search built for coding agents, written in Blood. Mmap trigram index, global daemon, token-budgeted output, MCP server.">
      <Hero />
      <main className={styles.main}>
        <section className={styles.section}>
          <div className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>Why agents need their own search</h2>
            <p className={styles.sectionSub}>
              Agents search constantly and pay twice: in wall-clock time when every
              query re-scans the tree, and in context window when results arrive
              unbounded. bloodgrep attacks both.
            </p>
          </div>
          <div className={styles.grid}>
            {features.map((f) => (
              <div className={styles.card} key={f.title}>
                <div className={styles.cardTop}>
                  <span className={styles.cardIcon}>{f.icon}</span>
                  <span className={styles.cardIndex} aria-hidden="true">{f.index}</span>
                </div>
                <h3>{f.title}</h3>
                <p>{f.body}</p>
              </div>
            ))}
          </div>
        </section>

        <section className={styles.section}>
          <div className={styles.sectionHeaderRow}>
            <div>
              <h2 className={styles.sectionTitle}>Measured, not promised</h2>
              <p className={styles.sectionSub}>
                Median of 7 runs, warm cache, <code>-l</code> mode. Full methodology
                and both corpora are in the <Link to="/docs/benchmarks">benchmarks</Link>.
              </p>
            </div>
            <Link className={styles.sectionLink} to="/docs/benchmarks">
              Read full benchmarks <span aria-hidden="true">→</span>
            </Link>
          </div>
          <div className={styles.statsGrid}>
            {stats.map((s) => (
              <div className={styles.card} key={s.num}>
                <div className={styles.statNum}>{s.num}</div>
                <h3>{s.label}</h3>
                <p>{s.body}</p>
              </div>
            ))}
          </div>
        </section>

        <section className={styles.section}>
          <div className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>Native in your agent</h2>
            <p className={styles.sectionSub}>
              Hooks redirect compatible grep calls to the index, session-start
              warms the daemon, and <code>bloodgrep doctor</code> verifies the
              binary, the daemon, and the configs setup recorded. All of it is
              idempotent and removable.
            </p>
          </div>
          <ul className={styles.agentGrid}>
            {agents.map((a) => (
              <li key={a.name}>
                <Link className={styles.agentCard} to="/docs/integrations">
                  <div className={styles.agentCardHead}>
                    <span className={styles.agentName}>{a.name}</span>
                    <span className={styles.agentArrow} aria-hidden="true">→</span>
                  </div>
                  <span className={styles.agentSummary}>{a.summary}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section className={styles.section}>
          <div className={styles.sectionHeader}>
            <h2 className={styles.sectionTitle}>One line to install</h2>
          </div>
          <CodeBlock language="bash">
            curl --proto '=https' --tlsv1.2 -fsSL https://raw.githubusercontent.com/Zozi96/bloodgrep/main/install.sh | sh
          </CodeBlock>
          <div className={styles.installLinks}>
            <Link to="/docs/install">
              Checksums, flags &amp; source builds <span aria-hidden="true">→</span>
            </Link>
            <Link to="/docs/commands">
              Verify setup with <code>bloodgrep doctor</code> <span aria-hidden="true">→</span>
            </Link>
          </div>
        </section>
      </main>
    </Layout>
  );
}
