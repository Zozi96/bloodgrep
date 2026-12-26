/**
 * How spoor fits a text page into a token budget, as src/budget/budget.blood
 * does it: render, and while that is too long let go of the last shown match
 * of the last file, or of the file itself when only one is left.
 */

export const BYTES_PER_TOKEN = 4;

export type Match = {line: number; text: string};
export type Result = {path: string; matches: readonly Match[]};

export type Page = {
  /** Matches shown per file. Shorter than the results when files are left out. */
  shown: number[];
  headers: string[];
  scope: string;
  /** What was left out, or empty when nothing was. */
  notice: string;
  bytes: number;
};

const FILTERS = 'hidden=false, no_ignore=false, include_noise=false';

export const matchLine = ({line, text}: Match): string => `  L${line}: ${text}`;

function render(results: readonly Result[], shown: number[], examined: number, root: string): Page {
  let left = 0;
  results.forEach(({matches}, i) => {
    left += matches.length - (shown[i] ?? 0);
  });
  const headers = shown.map((n, i) => {
    const {path, matches} = results[i]!;
    const cut = matches.length - n;
    return `${path} (${matches.length} matches${cut > 0 ? `, +${cut} omitted` : ''})`;
  });
  const scope = `scope: ${examined} examined, ${results.length} matched, roots=${root}, ${FILTERS}`;
  const files = results.length - shown.length;
  const notice =
    left > 0
      ? `... (+${left} omitted matches across ${files} files; narrow with --max-tokens)`
      : '';
  const lines = [
    ...headers.flatMap((header, i) => [
      header,
      ...results[i]!.matches.slice(0, shown[i]).map(matchLine),
    ]),
    scope,
    ...(notice ? [notice] : []),
  ];
  return {shown, headers, scope, notice, bytes: lines.reduce((sum, l) => sum + l.length + 1, 0)};
}

export function fit(
  results: readonly Result[],
  tokens: number,
  examined: number,
  root: string,
): Page {
  let shown = results.map(({matches}) => matches.length);
  for (;;) {
    const page = render(results, shown, examined, root);
    if (page.bytes <= tokens * BYTES_PER_TOKEN || shown.length === 0) return page;
    const last = shown[shown.length - 1]!;
    shown = last > 1 ? [...shown.slice(0, -1), last - 1] : shown.slice(0, -1);
  }
}
