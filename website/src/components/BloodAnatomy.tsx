import {useId, useRef, useState, type CSSProperties, type ReactNode} from 'react';
import clsx from 'clsx';
import {useSeen} from '@site/src/lib/motion';
import {OutArrow} from './BloodPrimitives';
import {InkTabs} from './InkTabs';
import styles from './BloodAnatomy.module.css';

type TabId = 'effects' | 'mmap' | 'manifest';

type AnnotatedLine = {
  code: string;
  mark?: string;
  cut?: 1 | 2 | 3 | 4;
  note?: string;
};

type AnatomyTab = {
  id: TabId;
  label: string;
  sourcePath: string;
  githubUrl: string;
  caption: string;
  lines: readonly AnnotatedLine[];
};

const ANATOMY_TABS: readonly AnatomyTab[] = [
  {
    id: 'effects',
    label: 'Typed effects',
    sourcePath: 'src/main.blood',
    githubUrl: 'https://github.com/Zozi96/spoor/blob/main/src/main.blood',
    caption: 'Capabilities live in function signatures; live OS services swap cleanly via provide.',
    lines: [
      {
        code: 'pub fn main() -> u8 needs { std.sys.Host } {',
        mark: 'needs { std.sys.Host }',
        cut: 1,
        note: 'host capabilities declared in signature',
      },
      {code: '    let args: Vec<str> = std.os.args()'},
      {code: '    if cmd == "search" {'},
      {
        code: '        provide { std.os.Libc, daemon.SockTimeoutSys } {',
        mark: 'provide',
        cut: 2,
        note: 'swap live OS services for test doubles',
      },
      {
        code: '            provide { std.tasks.PoolTasks } {',
        note: 'parallel verification on Blood task pool',
      },
      {code: '                return cli.search(rest, VERSION)'},
      {code: '            }'},
      {code: '        }'},
      {code: '    }'},
      {code: '}'},
    ],
  },
  {
    id: 'mmap',
    label: 'mmap segment',
    sourcePath: 'src/index/format.blood',
    githubUrl: 'https://github.com/Zozi96/spoor/blob/main/src/index/format.blood',
    caption: 'Value structs and compile-time derives map directly over base.bgi postings with zero GC.',
    lines: [
      {code: 'namespace spoor.index'},
      {code: ''},
      {
        code: 'priv const BASE_MAGIC: [u8] = b"BGIDX002"',
        mark: 'b"BGIDX002"',
        cut: 3,
        note: 'immutable base.bgi header magic',
      },
      {code: 'priv const BASE_TRAILER: [u8] = b"BGIEND02"'},
      {code: 'priv const FORMAT_VERSION: u32 = 2u32'},
      {code: ''},
      {
        code: '@derive(Copy)',
        mark: '@derive(Copy)',
        cut: 4,
        note: 'compile-time derive, zero heap alloc',
      },
      {code: 'pub struct PostingRef {'},
      {
        code: '    pub doc_freq: u32,',
        note: 'direct O(1) slice into mmap postings',
      },
      {code: '    pub is_bitset: bool,'},
      {code: '    pub off: u64,'},
      {code: '    pub byte_len: u64,'},
      {code: '}'},
    ],
  },
  {
    id: 'manifest',
    label: 'Zero C or Rust',
    sourcePath: 'package.blood',
    githubUrl: 'https://github.com/Zozi96/spoor/blob/main/package.blood',
    caption: 'Every dependency — regex, directory walk, and filesystem watch — is a pinned Blood package.',
    lines: [
      {code: 'Package {'},
      {code: '    name: "spoor"'},
      {code: '    version: "0.3.0"'},
      {code: '    entry: "spoor.main"'},
      {code: '    ffi: Ffi { symbols: ["mallopt", "setsockopt"] }'},
      {code: '    deps: ['},
      {
        code: '        Dep { name: "regex", source: .Blood },',
        mark: '.Blood',
        cut: 1,
        note: 'linear-time regex, native Blood pkg',
      },
      {
        code: '        Dep { name: "walk",  source: .Blood, caps: [.Env, .Fs], allow_ffi: true },',
        mark: 'caps: [.Env, .Fs]',
        cut: 2,
        note: 'capability-gated directory walker',
      },
      {
        code: '        Dep { name: "watch", source: .Blood, caps: [.Clock, .Env, .Fs], allow_ffi: true }',
        note: '0 ms freshness drain on query',
      },
      {code: '    ]'},
      {code: '}'},
    ],
  },
];

const BLOOD_KEYWORDS = new Set([
  'namespace',
  'pub',
  'priv',
  'fn',
  'struct',
  'enum',
  'const',
  'type',
  'where',
  'test',
  'let',
  'if',
  'else',
  'match',
  'return',
  'needs',
  'fails',
  'provide',
  'true',
  'false',
]);

const BLOOD_SCALARS = new Set([
  'u8',
  'u16',
  'u32',
  'u64',
  'i8',
  'i16',
  'i32',
  'i64',
  'f32',
  'f64',
  'bool',
  'str',
]);

const TOKEN_RE =
  /(b?"(?:\\.|[^"\\])*")|(@[a-z_][a-z0-9_]*)|(\b(?:0x[0-9a-fA-F_]+|\d[\d_]*(?:[ui](?:8|16|32|64)|f32|f64)?)\b)|(\b[A-Za-z_][A-Za-z0-9_]*\b)|(->|=>|::|[{}()[\];,.:=])|(\s+|.)/g;

function highlightBloodSnippet(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  let idx = 0;
  TOKEN_RE.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = TOKEN_RE.exec(text)) !== null) {
    const [full, strTok, attrTok, numTok, wordTok, punctTok] = match;
    if (strTok) {
      out.push(
        <span key={idx++} className={styles.tkStr}>
          {full}
        </span>,
      );
    } else if (attrTok) {
      out.push(
        <span key={idx++} className={styles.tkFn}>
          {full}
        </span>,
      );
    } else if (numTok) {
      out.push(
        <span key={idx++} className={styles.tkStr}>
          {full}
        </span>,
      );
    } else if (wordTok) {
      if (BLOOD_KEYWORDS.has(wordTok)) {
        out.push(
          <span key={idx++} className={styles.tkKw}>
            {full}
          </span>,
        );
      } else if (BLOOD_SCALARS.has(wordTok) || /^[A-Z]/.test(wordTok)) {
        out.push(
          <span key={idx++} className={styles.tkType}>
            {full}
          </span>,
        );
      } else {
        const nextChar = text[TOKEN_RE.lastIndex];
        if (nextChar === '(') {
          out.push(
            <span key={idx++} className={styles.tkFn}>
              {full}
            </span>,
          );
        } else {
          out.push(full);
        }
      }
    } else if (punctTok) {
      out.push(
        <span key={idx++} className={styles.tkPunct}>
          {full}
        </span>,
      );
    } else {
      out.push(full);
    }
  }
  return out;
}

function renderCodeWithMark(line: AnnotatedLine): ReactNode {
  if (!line.code) return '\u00a0';
  if (!line.mark) return highlightBloodSnippet(line.code);
  const at = line.code.indexOf(line.mark);
  if (at < 0) return highlightBloodSnippet(line.code);
  const before = line.code.slice(0, at);
  const after = line.code.slice(at + line.mark.length);
  return (
    <>
      {before ? highlightBloodSnippet(before) : null}
      <mark className={styles.codeMark} data-cut={line.cut ?? 1}>
        {line.mark}
      </mark>
      {after ? highlightBloodSnippet(after) : null}
    </>
  );
}

export function BloodAnatomy({className}: {className?: string}) {
  const baseId = useId();
  const [active, setActive] = useState<TabId>('effects');
  const cardRef = useRef<HTMLDivElement>(null);
  const seen = useSeen(cardRef);

  const currentTab =
    ANATOMY_TABS.find((t) => t.id === active) ?? ANATOMY_TABS[0]!;

  let noteCounter = 0;
  const annotatedLines = currentTab.lines.map((line) => {
    if (!line.note) return {...line, noteNum: undefined};
    noteCounter += 1;
    return {...line, noteNum: noteCounter};
  });
  const footnotes = annotatedLines.filter((l) => l.note && l.noteNum);

  return (
    <div
      ref={cardRef}
      className={clsx(styles.card, className)}
      data-seen={seen ? '' : undefined}>
      <div className={styles.head}>
        <InkTabs
          tabs={ANATOMY_TABS}
          active={active}
          onChange={setActive}
          label="Blood source code exhibits"
          idBase={baseId}
        />
        <span className={styles.fileTag}>{currentTab.sourcePath}</span>
      </div>

      <div
        role="tabpanel"
        id={`${baseId}-panel-${currentTab.id}`}
        aria-labelledby={`${baseId}-tab-${currentTab.id}`}
        tabIndex={0}
        className={styles.stage}>
        <p className={styles.caption}>{currentTab.caption}</p>

        <pre key={currentTab.id} className={styles.codeBlock}>
          {annotatedLines.map((line, i) => (
            <span
              key={i}
              className={styles.row}
              style={{'--i': i} as CSSProperties}>
              <code className={styles.code}>
                {renderCodeWithMark(line)}
                {line.noteNum ? (
                  <sup className={styles.sup} aria-hidden="true">
                    {line.noteNum}
                  </sup>
                ) : null}
              </code>
              {line.note ? (
                <i className={styles.note}>{line.note}</i>
              ) : null}
            </span>
          ))}
        </pre>

        {footnotes.length > 0 ? (
          <ol className={styles.footnotes}>
            {footnotes.map((item) => (
              <li key={item.noteNum} className={styles.footnoteItem}>
                <span className={styles.footnoteNum}>{item.noteNum}</span>
                <span>{item.note}</span>
              </li>
            ))}
          </ol>
        ) : null}
      </div>

      <div className={styles.foot}>
        <span>
          Blood 0.0.22 (pre-alpha), no garbage collector, no custom C or Rust files
        </span>
        <a
          className={styles.sourceLink}
          href={currentTab.githubUrl}
          target="_blank"
          rel="noopener noreferrer">
          View file <OutArrow />
        </a>
      </div>
    </div>
  );
}
