import {useState, type ReactNode} from 'react';
import {panOf, play} from '@site/src/lib/sound';
import {Lab} from './Lab';
import styles from './ToolsLab.module.css';

const TOOLS = [
  {name: 'search_code', kind: 'read-only', does: 'Regex, literal, boolean and proximity search, with every search flag of the CLI.'},
  {name: 'find_files', kind: 'read-only', does: 'File names, paths, globs and types, straight from daemon memory.'},
  {name: 'read_code', kind: 'read-only', does: 'One definition, a line window or an outline of a file, with content hashes.'},
  {name: 'graph', kind: 'read-only', does: 'Symbols and the code graph: callers, callees, impact, call paths, dead code.'},
  {name: 'workspace_changes', kind: 'read-only', does: 'What changed: files, symbols, or references left dangling by a delete or a rename.'},
  {name: 'edit_code', kind: 'writes', does: 'Rename, replace, edit or insert. Edits of several files are a dry-run diff first.'},
  {name: 'index_manage', kind: 'writes', does: 'The index: its status, a build, or dropping it.'},
] as const;

/** The seven tools an agent sees, and what each one is for. */
export function ToolsLab(): ReactNode {
  const [at, setAt] = useState(0);
  const tool = TOOLS[at]!;
  return (
    <Lab about="what an agent gets from spoor mcp." prompt="pick a tool.">
      <ul className={styles.tools}>
        {TOOLS.map(({name}, i) => (
          <li key={name}>
            <button
              type="button"
              aria-pressed={i === at}
              onClick={(e) => {
                if (i !== at) play('stamp', {pan: panOf(e.currentTarget.getBoundingClientRect().left), gain: 0.8});
                setAt(i);
              }}>
              {name}
            </button>
          </li>
        ))}
      </ul>
      <p key={at} className={styles.does} aria-live="polite">
        <span data-kind={tool.kind}>{tool.kind}</span> {tool.does}
      </p>
    </Lab>
  );
}
