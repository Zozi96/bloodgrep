import fs from 'node:fs/promises';
import path from 'node:path';
import type {LoadContext, Plugin} from '@docusaurus/types';
import type {
  ChangelogBlock,
  ChangelogData,
  ChangelogGroup,
  ChangelogItem,
  ChangelogRelease,
} from '../src/lib/changelog';

const REPO_BLOB = 'https://github.com/Zozi96/spoor/blob/main/';

/** Rewrite repo-relative markdown links so they work from the docs site. */
function rewriteLinks(text: string): string {
  return text.replace(
    /\]\((?!https?:\/\/|mailto:|#)([^)\s]+)\)/g,
    (_m, target: string) => `](${REPO_BLOB}${target.replace(/^\.\//, '')})`,
  );
}

const slugOf = (version: string): string =>
  version.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

function parseChangelog(raw: string): ChangelogData {
  const lines = raw.replace(/\r\n/g, '\n').split('\n');

  // Collect reference link definitions like `[0.3.1]: https://...`.
  const refLinks = new Map<string, string>();
  const bodyLines: string[] = [];
  for (const line of lines) {
    const ref = /^\[([^\]]+)\]:\s*(\S+)\s*$/.exec(line);
    if (ref) {
      refLinks.set(ref[1]!, ref[2]!);
    } else {
      bodyLines.push(line);
    }
  }

  const intro: string[] = [];
  const releases: ChangelogRelease[] = [];

  const state: {
    release: ChangelogRelease | null;
    group: ChangelogGroup | null;
    list: ChangelogItem[] | null;
    paragraph: string[];
  } = {
    release: null,
    group: null,
    list: null,
    paragraph: [],
  };

  const flushParagraph = () => {
    if (!state.paragraph.length) return;
    const text = rewriteLinks(state.paragraph.join(' ').trim());
    state.paragraph = [];
    if (!text) return;
    if (!state.release) {
      intro.push(text);
    } else if (!state.group) {
      state.release.intro.push(text);
    } else {
      state.list = null;
      state.group.blocks.push({kind: 'note', text});
    }
  };

  const ensureList = (): ChangelogItem[] => {
    if (!state.group) {
      state.group = {title: '', blocks: []};
      state.release!.groups.push(state.group);
    }
    if (!state.list) {
      const block: ChangelogBlock = {kind: 'list', items: []};
      state.group.blocks.push(block);
      state.list = block.items;
    }
    return state.list;
  };

  for (const line of bodyLines) {
    if (line.startsWith('# ')) continue;

    const releaseMatch = /^## \[([^\]]+)\](?:\s*-\s*(.+))?$/.exec(line);
    if (releaseMatch) {
      flushParagraph();
      const version = releaseMatch[1]!.trim();
      const date = releaseMatch[2]?.trim();
      state.group = null;
      state.list = null;
      state.release = {
        id: slugOf(version),
        version,
        ...(date ? {date} : {}),
        ...(refLinks.get(version) ? {url: refLinks.get(version)} : {}),
        unreleased: version.toLowerCase() === 'unreleased',
        intro: [],
        groups: [],
      };
      releases.push(state.release);
      continue;
    }

    const groupMatch = /^### (.+)$/.exec(line);
    if (groupMatch && state.release) {
      flushParagraph();
      state.list = null;
      state.group = {title: groupMatch[1]!.trim(), blocks: []};
      state.release.groups.push(state.group);
      continue;
    }

    if (!line.trim()) {
      flushParagraph();
      continue;
    }

    // Nested bullet (`  - ...`) under the most recent top-level list item.
    const subBullet = /^  +-\s+(.*)$/.exec(line);
    if (subBullet && state.release && state.list && state.list.length > 0) {
      flushParagraph();
      const parent = state.list[state.list.length - 1]!;
      parent.children ??= [];
      parent.children.push(rewriteLinks(subBullet[1]!.trim()));
      continue;
    }

    // Top-level bullet (`- ...`).
    const topBullet = /^-\s+(.*)$/.exec(line);
    if (topBullet && state.release) {
      flushParagraph();
      const list = ensureList();
      list.push({text: rewriteLinks(topBullet[1]!.trim())});
      continue;
    }

    // Continuation line of a wrapped bullet item (`  text...`).
    if (/^  +\S/.test(line) && state.list && state.list.length > 0) {
      const parent = state.list[state.list.length - 1]!;
      const extra = rewriteLinks(line.trim());
      if (parent.children && parent.children.length > 0) {
        const last = parent.children.length - 1;
        parent.children[last] = `${parent.children[last]} ${extra}`;
      } else {
        parent.text = `${parent.text} ${extra}`;
      }
      continue;
    }

    // Plain paragraph or standalone note.
    state.list = null;
    state.paragraph.push(line.trim());
  }

  flushParagraph();

  return {intro, releases};
}

/** Reads repository root CHANGELOG.md and exposes structured release data to the site. */
export default function changelog({siteDir}: LoadContext): Plugin<ChangelogData> {
  const file = path.resolve(siteDir, '..', 'CHANGELOG.md');

  return {
    name: 'changelog',

    getPathsToWatch: () => [file],

    async loadContent() {
      const raw = await fs.readFile(file, 'utf8');
      return parseChangelog(raw);
    },

    async contentLoaded({content, actions}) {
      await actions.createData('changelog.json', content);
    },
  };
}
