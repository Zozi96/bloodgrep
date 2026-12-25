/** The `spoor.bench/v1` format. data/benchmarks/README.md explains it. */

export const TOPICS = [
  'search',
  'index',
  'languages',
  'graph',
  'agents',
  'versions',
] as const;
export const UNITS = ['ms', 'bytes', 'tokens', 'percent', 'files', 'count', 'kB'] as const;

export type Topic = (typeof TOPICS)[number];
export type Unit = (typeof UNITS)[number];
export type Value = number | string | null;

export type Column = {
  id: string;
  label: string;
  /** Who produced the numbers. spoor's own columns say "spoor". */
  tool?: string;
  unit?: Unit;
  note?: string;
};

export type Row = {
  id?: string;
  label: string;
  query?: string;
  files?: number;
  unit?: Unit;
  note?: string;
  values: Record<string, Value>;
};

export type Table = {
  id: string;
  topic: Topic;
  title: string;
  corpus?: string;
  unit?: Unit;
  /** What the bars compare: the cells of a row, or the cells of a column. */
  scale?: 'row' | 'column';
  better?: 'lower' | 'higher';
  /** Offer this table in the race. Needs a corpus, ms and a rival. */
  race?: boolean;
  note?: string;
  columns: Column[];
  rows: Row[];
};

export type Run = {
  schema: 'spoor.bench/v1';
  title: string;
  date: string;
  /** First spoor release that contains the measured code. */
  release: string;
  build: string;
  machine: string;
  method: string;
  /** Heading anchor in BENCHMARKS.md, when the run is written up there. */
  source?: string;
  corpora: Record<string, {label: string; detail: string}>;
  tables: Table[];
};

/** A run as the plugin hands it to the site. */
export type LoadedRun = Run & {id: string; upcoming: boolean};

export const OURS = 'spoor';

const plain = (n: number, digits = 0, min = digits) =>
  n.toLocaleString('en-US', {
    minimumFractionDigits: min,
    maximumFractionDigits: digits,
  });

export const unitOf = (table: Table, row: Row, column: Column): Unit | undefined =>
  row.unit ?? column.unit ?? table.unit;

/** Decimals a set of numbers needs so that they line up. */
export function decimals(values: readonly Value[]): number {
  return values.reduce<number>((most, value) => {
    if (typeof value !== 'number') return most;
    const fraction = String(value).split('.')[1];
    return Math.max(most, Math.min(2, fraction?.length ?? 0));
  }, 0);
}

export function formatNumber(value: number, unit?: Unit, digits = decimals([value])): string {
  if (unit !== 'bytes') return plain(value, digits);
  if (value >= 1e9) return `${plain(value / 1e9, 1)} GB`;
  if (value >= 1e6) return `${plain(value / 1e6, 1)} MB`;
  return `${plain(value)} B`;
}

const SUFFIX: Partial<Record<Unit, string>> = {
  ms: ' ms',
  percent: '%',
  tokens: ' tokens',
  files: ' files',
  kB: ' kB',
};

export const formatWithUnit = (value: number, unit?: Unit, digits?: number): string =>
  formatNumber(value, unit, digits) + ((unit && SUFFIX[unit]) ?? '');

/** 15.3, 6.4, 262: one decimal until the number is large enough without it. */
export const formatRatio = (ratio: number): string =>
  `${plain(ratio, ratio >= 100 ? 0 : 1)}×`;

export function median(values: readonly number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid]! : (sorted[mid - 1]! + sorted[mid]!) / 2;
}
