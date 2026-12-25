import fs from 'node:fs/promises';
import path from 'node:path';
import type {LoadContext, Plugin} from '@docusaurus/types';
import {
  OURS,
  TOPICS,
  UNITS,
  unitOf,
  type LoadedRun,
  type Run,
} from '../src/lib/benchmarks';

const FILE = /^\d{4}-\d{2}-\d{2}-\d{2}-[a-z0-9.-]+\.json$/;
const VERSION = /^\d+\.\d+\.\d+$/;

const newer = (a: string, b: string): boolean =>
  a.localeCompare(b, 'en', {numeric: true}) > 0;

/** Everything wrong with a run, in words that say what to fix. */
function problems(run: Run): string[] {
  const out: string[] = [];
  const text = (at: string, value: unknown) => {
    if (typeof value !== 'string' || !value) out.push(`${at} must be text`);
  };
  const known = (at: string, value: unknown, list: readonly string[]) => {
    if (!list.includes(value as string)) {
      out.push(`${at} is ${JSON.stringify(value)}; use one of ${list.join(', ')}`);
    }
  };
  const only = (at: string, value: object, keys: string) => {
    for (const key of Object.keys(value)) {
      if (!keys.split(' ').includes(key)) out.push(`${at} has an unknown field "${key}"`);
    }
  };

  known('schema', run.schema, ['spoor.bench/v1']);
  only('the run', run, 'schema title date release build machine method source corpora tables');
  for (const key of ['title', 'date', 'build', 'machine', 'method'] as const) text(key, run[key]);
  if (!VERSION.test(run.release)) out.push('release must be X.Y.Z');
  if (!Array.isArray(run.tables) || !run.tables.length) return [...out, 'tables must not be empty'];
  for (const [id, corpus] of Object.entries(run.corpora ?? {})) {
    text(`corpora.${id}.label`, corpus.label);
    text(`corpora.${id}.detail`, corpus.detail);
  }

  const seen = new Set<string>();
  for (const table of run.tables) {
    const at = `table "${table.id}"`;
    text(`${at} id`, table.id);
    text(`${at} title`, table.title);
    if (seen.has(table.id)) out.push(`${at} appears twice`);
    seen.add(table.id);
    only(at, table, 'id topic title corpus unit scale better race note columns rows');
    known(`${at} topic`, table.topic, TOPICS);
    if (table.unit) known(`${at} unit`, table.unit, UNITS);
    if (table.scale) known(`${at} scale`, table.scale, ['row', 'column']);
    if (table.better) known(`${at} better`, table.better, ['lower', 'higher']);
    if (table.corpus && !run.corpora?.[table.corpus]) {
      out.push(`${at} names the corpus "${table.corpus}", which is not in corpora`);
    }
    if (!table.columns?.length || !table.rows?.length) {
      out.push(`${at} needs columns and rows`);
      continue;
    }

    const ids = table.columns.map((column) => column.id);
    if (new Set(ids).size !== ids.length) out.push(`${at} has two columns with the same id`);
    for (const column of table.columns) {
      only(`${at} column "${column.id}"`, column, 'id label tool unit note');
      text(`${at} column "${column.id}" label`, column.label);
      if (column.unit) known(`${at} column "${column.id}" unit`, column.unit, UNITS);
    }
    for (const row of table.rows) {
      const where = `${at} row "${row.label}"`;
      only(where, row, 'id label query files unit note values');
      text(`${where} label`, row.label);
      if (row.unit) known(`${where} unit`, row.unit, UNITS);
      for (const [id, value] of Object.entries(row.values ?? {})) {
        if (!ids.includes(id)) out.push(`${where} has a value for "${id}", which is not a column`);
        const fine =
          value === null ||
          typeof value === 'string' ||
          (typeof value === 'number' && Number.isFinite(value) && value >= 0);
        if (!fine) out.push(`${where} value "${id}" must be a number, text or null`);
      }
      if (table.scale === 'row') {
        const units = new Set(table.columns.map((column) => unitOf(table, row, column)));
        if (units.size > 1) out.push(`${where} compares different units side by side`);
      }
    }
    if (table.race) {
      const ours = table.columns.some((column) => column.tool === OURS);
      const rival = table.columns.some((column) => column.tool && column.tool !== OURS);
      if (!table.corpus || table.unit !== 'ms' || !ours || !rival) {
        out.push(`${at} has race on, so it needs a corpus, the unit ms, a spoor column and a rival`);
      }
    }
  }
  return out;
}

/**
 * Reads every run in data/benchmarks and hands it to the pages. Adding a file
 * is all it takes to publish a run; a malformed one stops the build.
 */
export default function benchmarks({siteDir}: LoadContext): Plugin<LoadedRun[]> {
  const dir = path.join(siteDir, 'data', 'benchmarks');

  return {
    name: 'benchmarks',

    getPathsToWatch: () => [`${dir}/*.json`],

    async loadContent() {
      const site = JSON.parse(await fs.readFile(path.join(siteDir, 'package.json'), 'utf8')) as {
        version: string;
      };
      const files = (await fs.readdir(dir)).filter((file) => file.endsWith('.json'));
      const errors: string[] = [];
      const runs = await Promise.all(
        files.sort().reverse().map(async (file): Promise<LoadedRun | null> => {
          if (!FILE.test(file)) errors.push(`${file}: name it YYYY-MM-DD-NN-topic.json`);
          try {
            const run = JSON.parse(await fs.readFile(path.join(dir, file), 'utf8')) as Run;
            errors.push(...problems(run).map((problem) => `${file}: ${problem}`));
            return {
              ...run,
              id: file.replace(/\.json$/, ''),
              upcoming: newer(run.release, site.version),
            };
          } catch (error) {
            errors.push(`${file}: ${(error as Error).message}`);
            return null;
          }
        }),
      );
      if (errors.length) {
        throw new Error(`Benchmark data in ${dir} is not valid:\n  ${errors.join('\n  ')}`);
      }
      return runs.filter((run) => run !== null);
    },

    async contentLoaded({content, actions}) {
      // Newest first, but never lead with a version nobody can install yet.
      const races = content.filter((run) => run.tables.some((table) => table.race));
      races.sort((a, b) => Number(a.upcoming) - Number(b.upcoming));
      const trimmed = races.map((run) => ({
        ...run,
        tables: run.tables.filter((table) => table.race || (table.topic === 'index' && table.corpus)),
      }));
      await actions.createData('headline.json', trimmed.slice(0, 1));
      await actions.createData('races.json', trimmed);
      await actions.createData('runs.json', content);
    },
  };
}
