import siteConfig from '@generated/docusaurus.config';
import type * as PrismNamespace from 'prismjs';
import type {Optional} from 'utility-types';

type PrismLanguageConfig = {
  additionalLanguages?: string[];
};

const BLOOD_GRAMMAR: PrismNamespace.Grammar = {
  comment: [
    {
      pattern: /(^|[^\\])\/\*[\s\S]*?(?:\*\/|$)/,
      lookbehind: true,
      greedy: true,
    },
    {
      pattern: /(^|[^\\:])\/\/.*/,
      lookbehind: true,
      greedy: true,
    },
  ],
  attribute: {
    pattern: /@[a-z_][a-z0-9_]*/,
    alias: 'decorator',
  },
  string: {
    pattern: /b?"(?:\\.|[^"\\\r\n])*"/,
    greedy: true,
  },
  boolean: /\b(?:true|false)\b/,
  keyword:
    /\b(?:namespace|pub|priv|fn|struct|enum|const|type|where|test|prop|let|loop|while|if|else|match|continue|break|return|requires|ensures|view|mut|move|self|Self|for|in|is|as|linear|trait|impl|service|layer|extern|needs|fails|fail|try|catch|provide|assert|quote|defer|errdefer|scope|fork|all|race|race_ok|with_timeout|bundle|default|shareable|from)\b/,
  builtin:
    /\b(?:u8|u16|u32|u64|i8|i16|i32|i64|f16|f32|f64|bool|str|Vec|Option|Result)\b/,
  'class-name': /\b[A-Z][A-Za-z0-9_]*\b/,
  function: /\b[a-z_][a-z0-9_]*(?=\s*\()/,
  number:
    /\b(?:0[xX][0-9a-fA-F_]+(?:[ui](?:8|16|32|64))?|0[oO][0-7_]+(?:[ui](?:8|16|32|64))?|0[bB][01_]+(?:[ui](?:8|16|32|64))?|\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?_?(?:[ui](?:8|16|32|64)|f32|f64)?)\b/,
  operator: /->|=>|::|\?\?|[+\-*/%=&|<>!?:]+/,
  punctuation: /[{}[\]();,.:]/,
};

export default function prismIncludeLanguages(
  PrismObject: typeof PrismNamespace,
): void {
  const {
    themeConfig: {prism},
  } = siteConfig;
  const {additionalLanguages} = prism as PrismLanguageConfig;

  const PrismBefore = globalThis.Prism;
  globalThis.Prism = PrismObject;

  (additionalLanguages ?? []).forEach((lang) => {
    if (lang === 'php') {
      require('prismjs/components/prism-markup-templating.js');
    }
    require(`prismjs/components/prism-${lang}`);
  });

  PrismObject.languages.blood = BLOOD_GRAMMAR;

  delete (globalThis as Optional<typeof globalThis, 'Prism'>).Prism;
  if (typeof PrismBefore !== 'undefined') {
    globalThis.Prism = PrismBefore;
  }
}
