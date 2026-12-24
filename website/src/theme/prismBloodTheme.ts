import type {PrismTheme} from 'prism-react-renderer';

/**
 * Blood "Six Printed Inks" syntax theme — faithful to anomalyco/blood's
 * printed-sheet palette on ink-black stock (#0d0c0c):
 *   - keywords / booleans / tags: crimson ink (#f03e56)
 *   - functions / calls / attrs:  crisp bone white (#ffffff)
 *   - types / builtins / flags:   warm slate (#a8a195)
 *   - strings / numbers / regex:  warm paper brass (#d1bc8c)
 *   - punctuation / operators:    stepped-back stone (#7e7973)
 *   - comments (italic):          ash gray (#807a72)
 */
export const bloodSheetPrismTheme: PrismTheme = {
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
