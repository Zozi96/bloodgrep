/**
 * A trigram index small enough to run in the page, over made-up files.
 *
 * It follows the rule spoor's own index follows: the pieces of a query can only
 * rule files out. Whether a line matches is decided by reading it.
 */

export type TinyFile = {path: string; line: string};

const THINGS = [
  'payment', 'order', 'user', 'session', 'token', 'cache', 'invoice', 'webhook',
  'queue', 'batch', 'report', 'search', 'email', 'account', 'ledger', 'audit',
] as const;
const ROLES = [
  'store', 'parser', 'client', 'worker', 'router', 'loader', 'guard', 'builder',
  'handler', 'schema',
] as const;
const FOLDERS = ['api', 'core', 'jobs', 'web', 'lib'] as const;

/** The files the default query is about, and where they sit among the rest. */
const PLANTED: Record<number, TinyFile> = {
  63: {path: 'src/payments/api.py', line: 'return refund_handler(req)'},
  178: {path: 'src/payments/refunds.py', line: 'def refund_handler(request):'},
  // Every piece of `refund_handler` is in these two, and the word is not.
  44: {path: 'src/games/cards.py', line: 'refund_hand(deck); handler = None'},
  150: {path: 'src/legacy/till.py', line: 'refund_handle = open_handler(till)'},
};

export const FILE_COUNT = 238;

export const FILES: readonly TinyFile[] = Array.from({length: FILE_COUNT}, (_, i) => {
  const planted = PLANTED[i];
  if (planted) return planted;
  const n = (i * 7919 + 13) % 1009;
  const thing = THINGS[n % THINGS.length]!;
  const role = ROLES[Math.floor(n / 16) % ROLES.length]!;
  const folder = FOLDERS[n % FOLDERS.length]!;
  const name = `${thing}_${role}`;
  const line = [
    `def ${name}(req):`,
    `from .${thing} import ${role}`,
    `return ${name}(ctx)`,
    `${role} = make_${name}()`,
  ][n % 4]!;
  return {path: `src/${folder}/${name}${i % 3 ? '' : `_${i}`}.py`, line};
});

export const PIECE = 3;

export function piecesOf(text: string): string[] {
  const pieces = new Set<string>();
  for (let i = 0; i + PIECE <= text.length; i += 1) pieces.add(text.slice(i, i + PIECE));
  return [...pieces];
}

/** Piece → the files that hold it. */
const POSTINGS = new Map<string, Set<number>>();
FILES.forEach(({line}, i) => {
  for (const piece of piecesOf(line)) {
    const files = POSTINGS.get(piece);
    if (files) files.add(i);
    else POSTINGS.set(piece, new Set([i]));
  }
});

const NOBODY: ReadonlySet<number> = new Set();

export const filesWith = (piece: string): ReadonlySet<number> =>
  POSTINGS.get(piece) ?? NOBODY;

export type Verdict = {
  pieces: string[];
  /** Files the index cannot rule out. All of them when there is no piece. */
  nominated: ReadonlySet<number>;
  /** Files whose text was read and holds the query. */
  verified: ReadonlySet<number>;
};

export function look(query: string): Verdict {
  const pieces = piecesOf(query);
  let left = FILES.map((_, i) => i);
  for (const piece of pieces) {
    const files = filesWith(piece);
    left = left.filter((i) => files.has(i));
  }
  if (query === '') left = [];
  return {
    pieces,
    nominated: new Set(left),
    verified: new Set(left.filter((i) => FILES[i]!.line.includes(query))),
  };
}
