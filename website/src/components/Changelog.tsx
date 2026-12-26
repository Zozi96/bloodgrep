import {Fragment, type ReactNode} from 'react';
import changelog from '@generated/changelog/default/changelog.json';
import {OutArrow} from './BloodPrimitives';
import styles from './Changelog.module.css';

/**
 * Renders inline markdown from CHANGELOG.md: `code`, [links](url), **bold**,
 * and *italic* / _italic_. Code spans are tokenized first so characters inside
 * backticks are never parsed as emphasis or links.
 */
function Inline({text}: {text: string}): ReactNode {
  const nodes: ReactNode[] = [];
  let i = 0;
  let key = 0;
  let plain = '';

  const flushPlain = () => {
    if (!plain) return;
    nodes.push(<Fragment key={key++}>{plain}</Fragment>);
    plain = '';
  };

  while (i < text.length) {
    // 1. Inline code: `...`
    if (text[i] === '`') {
      const end = text.indexOf('`', i + 1);
      if (end !== -1) {
        flushPlain();
        nodes.push(<code key={key++}>{text.slice(i + 1, end)}</code>);
        i = end + 1;
        continue;
      }
    }

    // 2. Markdown link: [label](url) (supports nested `code` / emphasis in label)
    if (text[i] === '[') {
      let depth = 1;
      let j = i + 1;
      while (j < text.length && depth > 0) {
        if (text[j] === '`') {
          const codeEnd = text.indexOf('`', j + 1);
          if (codeEnd !== -1) {
            j = codeEnd + 1;
            continue;
          }
        }
        if (text[j] === '[') depth += 1;
        else if (text[j] === ']') depth -= 1;
        j += 1;
      }
      if (depth === 0 && text[j] === '(') {
        const close = text.indexOf(')', j + 1);
        if (close !== -1) {
          const label = text.slice(i + 1, j - 1);
          const href = text.slice(j + 1, close);
          if (/^https?:\/\//.test(href)) {
            flushPlain();
            nodes.push(
              <a
                key={key++}
                href={href}
                target="_blank"
                rel="noopener noreferrer">
                <Inline text={label} />
              </a>,
            );
            i = close + 1;
            continue;
          }
        }
      }
    }

    // 3. Bold: **...**
    if (text.startsWith('**', i)) {
      const end = text.indexOf('**', i + 2);
      if (end !== -1) {
        flushPlain();
        nodes.push(
          <strong key={key++}>
            <Inline text={text.slice(i + 2, end)} />
          </strong>,
        );
        i = end + 2;
        continue;
      }
    }

    // 4. Italic: *...* or boundary-delimited _..._
    const ch = text[i]!;
    if (
      (ch === '*' && text[i + 1] !== '*' && text[i + 1] !== ' ') ||
      (ch === '_' &&
        (i === 0 || /[\s(]/.test(text[i - 1]!)) &&
        text[i + 1] !== '_' &&
        text[i + 1] !== ' ')
    ) {
      let end = i + 1;
      let found = -1;
      while (end < text.length) {
        if (text[end] === '`') {
          const codeEnd = text.indexOf('`', end + 1);
          if (codeEnd !== -1) {
            end = codeEnd + 1;
            continue;
          }
        }
        if (
          text[end] === ch &&
          text[end - 1] !== ' ' &&
          (ch === '*' || end + 1 === text.length || /[\s).,;:!?]/.test(text[end + 1]!))
        ) {
          found = end;
          break;
        }
        end += 1;
      }
      if (found !== -1) {
        flushPlain();
        nodes.push(
          <em key={key++}>
            <Inline text={text.slice(i + 1, found)} />
          </em>,
        );
        i = found + 1;
        continue;
      }
    }

    plain += ch;
    i += 1;
  }

  flushPlain();
  return nodes;
}

export function Changelog(): ReactNode {
  return (
    <>
      {changelog.intro.length > 0 && (
        <div className={styles.lead}>
          {changelog.intro.map((p, idx) => (
            <p key={idx}>
              <Inline text={p} />
            </p>
          ))}
        </div>
      )}

      <nav aria-label="Jump to release">
        <ul className={styles.jump}>
          {changelog.releases.map((release) => (
            <li key={release.id}>
              <a className={styles.jumpLink} href={`#${release.id}`}>
                <span>{release.unreleased ? 'Unreleased' : `v${release.version}`}</span>
                {release.date && <span className={styles.jumpDate}>{release.date}</span>}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      {changelog.releases.map((release) => (
        <section
          key={release.id}
          id={release.id}
          className={styles.release}
          aria-labelledby={`${release.id}-heading`}>
          <header className={styles.releaseHead}>
            <h2 id={`${release.id}-heading`} className={styles.releaseTitle}>
              <span>{release.unreleased ? 'Unreleased' : `v${release.version}`}</span>
              {release.unreleased && (
                <span className={styles.unreleasedTag}>in progress</span>
              )}
            </h2>
            <div className={styles.releaseMeta}>
              {release.date && <time dateTime={release.date}>{release.date}</time>}
              {release.url && (
                <a
                  className={styles.compareLink}
                  href={release.url}
                  target="_blank"
                  rel="noopener noreferrer">
                  {release.unreleased ? 'Diff on GitHub' : 'Compare'}
                  <OutArrow />
                </a>
              )}
            </div>
          </header>

          {release.intro.map((p, idx) => (
            <p key={idx} className={styles.releaseIntro}>
              <Inline text={p} />
            </p>
          ))}

          {release.groups.map((group, gIdx) => (
            <div key={`${release.id}-${group.title}-${gIdx}`} className={styles.group}>
              {group.title && <h3 className={styles.groupTitle}>{group.title}</h3>}
              {group.blocks.map((block, bIdx) =>
                block.kind === 'note' ? (
                  <p key={bIdx} className={styles.note}>
                    <Inline text={block.text} />
                  </p>
                ) : (
                  <ul key={bIdx} className={styles.list}>
                    {block.items.map((item, iIdx) => (
                      <li key={iIdx}>
                        <Inline text={item.text} />
                        {item.children && item.children.length > 0 && (
                          <ul className={styles.subList}>
                            {item.children.map((child, cIdx) => (
                              <li key={cIdx}>
                                <Inline text={child} />
                              </li>
                            ))}
                          </ul>
                        )}
                      </li>
                    ))}
                  </ul>
                ),
              )}
            </div>
          ))}
        </section>
      ))}
    </>
  );
}
