import type {PrismTheme} from 'prism-react-renderer';

/**
 * Blood "Six Printed Inks" dark syntax theme — faithful to anomalyco/blood's
 * printed-sheet palette on ink-black stock (#0d0c0c):
 *   - keywords / booleans / tags: crimson ink (#f03e56)
 *   - functions / calls / attrs:  crisp bone white (#ffffff)
 *   - types / builtins / flags:   warm slate (#a8a195)
 *   - strings / numbers / regex:  warm paper brass (#d1bc8c)
 *   - punctuation / operators:    stepped-back stone (#7e7973)
 *   - comments (italic):          ash gray (#807a72)
 */
export const bloodSheetPrismDarkTheme: PrismTheme = {
  plain: {
    color: '#e6e2dc',
    backgroundColor: '#0d0c0c',
  },
  styles: [
    {
      types: ['comment', 'prolog', 'doctype', 'cdata'],
      style: {
        color: '#807a72',
        fontStyle: 'italic',
      },
    },
    {
      types: ['punctuation', 'operator'],
      style: {
        color: '#7e7973',
      },
    },
    {
      types: ['keyword', 'boolean', 'tag', 'selector', 'important', 'atrule'],
      style: {
        color: '#f03e56',
      },
    },
    {
      types: ['deleted'],
      style: {
        color: '#f03e56',
      },
    },
    {
      types: ['function', 'method', 'attr-name', 'decorator', 'attribute'],
      style: {
        color: '#ffffff',
      },
    },
    {
      types: ['class-name', 'builtin', 'constant', 'symbol', 'namespace'],
      style: {
        color: '#a8a195',
      },
    },
    {
      types: [
        'string',
        'char',
        'number',
        'regex',
        'attr-value',
        'inserted',
        'url',
      ],
      style: {
        color: '#d1bc8c',
      },
    },
    {
      types: ['property', 'variable', 'parameter'],
      style: {
        color: '#e6e2dc',
      },
    },
  ],
};

/**
 * "Archival Cream Broadsheet, Printed in Blood" light syntax theme —
 * WCAG AA/AAA printed inks on warm archival stock (#eeebe3):
 *   - keywords / booleans / tags: deep printed crimson (#b5122b)
 *   - functions / calls / attrs:  carbon black (#111010)
 *   - types / builtins / flags:   warm archival slate (#524c44)
 *   - strings / numbers / regex:  iron-gall archival brass (#7a5614)
 *   - punctuation / operators:    warm stone (#6b645c)
 *   - comments (italic):          warm stone (#6b645c)
 */
export const bloodSheetPrismLightTheme: PrismTheme = {
  plain: {
    color: '#24211f',
    backgroundColor: '#eeebe3',
  },
  styles: [
    {
      types: ['comment', 'prolog', 'doctype', 'cdata'],
      style: {
        color: '#6b645c',
        fontStyle: 'italic',
      },
    },
    {
      types: ['punctuation', 'operator'],
      style: {
        color: '#6b645c',
      },
    },
    {
      types: [
        'keyword',
        'boolean',
        'tag',
        'selector',
        'important',
        'atrule',
        'deleted',
      ],
      style: {
        color: '#b5122b',
      },
    },
    {
      types: ['function', 'method', 'attr-name', 'decorator', 'attribute'],
      style: {
        color: '#111010',
      },
    },
    {
      types: ['class-name', 'builtin', 'constant', 'symbol', 'namespace'],
      style: {
        color: '#524c44',
      },
    },
    {
      types: [
        'string',
        'char',
        'number',
        'regex',
        'attr-value',
        'inserted',
        'url',
      ],
      style: {
        color: '#7a5614',
      },
    },
    {
      types: ['property', 'variable', 'parameter'],
      style: {
        color: '#24211f',
      },
    },
  ],
};

/** Backwards-compatible alias for the ink-black dark theme. */
export const bloodSheetPrismTheme: PrismTheme = bloodSheetPrismDarkTheme;
