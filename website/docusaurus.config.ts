import defaultTemplate from '@docusaurus/core/lib/ssg/ssgTemplate.html.js';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';
import {
  bloodSheetPrismDarkTheme,
  bloodSheetPrismLightTheme,
} from './src/theme/prismBloodTheme';

const config: Config = {
  title: 'spoor',
  tagline: 'Indexed code search built for coding agents. Written in Blood.',
  favicon: 'img/icon.svg',

  future: {
    v4: true,
  },

  url: 'https://zozi96.github.io',
  baseUrl: '/spoor/',

  organizationName: 'Zozi96',
  projectName: 'spoor',

  // The stock page without its "generator" tag.
  ssrTemplate: defaultTemplate.replace(/^.*name="generator".*\n/m, ''),

  onBrokenLinks: 'throw',
  onBrokenAnchors: 'throw',

  headTags: [
    {
      tagName: 'meta',
      attributes: {name: 'author', content: 'Zozimo Fernández (Zozi96)'},
    },
    {
      tagName: 'meta',
      attributes: {
        name: 'color-scheme',
        content: 'light dark',
      },
    },
    {
      tagName: 'meta',
      attributes: {
        name: 'theme-color',
        media: '(prefers-color-scheme: light)',
        content: '#f5f2ec',
      },
    },
    {
      tagName: 'meta',
      attributes: {
        name: 'theme-color',
        media: '(prefers-color-scheme: dark)',
        content: '#0a0a0a',
      },
    },
    {
      tagName: 'link',
      attributes: {
        rel: 'preconnect',
        href: 'https://fonts.googleapis.com',
      },
    },
    {
      tagName: 'link',
      attributes: {
        rel: 'preconnect',
        href: 'https://fonts.gstatic.com',
        crossorigin: 'anonymous',
      },
    },
  ],

  stylesheets: [
    'https://fonts.googleapis.com/css2?family=Anton&family=IBM+Plex+Mono:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap',
  ],

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  plugins: ['./plugins/benchmarks.ts'],

  presets: [
    [
      'classic',
      {
        docs: {
          sidebarPath: './sidebars.ts',
          breadcrumbs: false,
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  themeConfig: {
    image: 'img/social-card.png',
    colorMode: {
      defaultMode: 'dark',
      disableSwitch: false,
      respectPrefersColorScheme: true,
    },
    navbar: {
      title: 'spoor',
      logo: {
        alt: '',
        src: 'img/icon.svg',
      },
      items: [
        {type: 'docSidebar', sidebarId: 'docs', position: 'left', label: 'Docs'},
        {to: '/docs/benchmarks', label: 'Benchmarks', position: 'left'},
        {to: '/docs/integrations', label: 'Integrations', position: 'left'},
        {
          href: 'https://github.com/Zozi96/spoor',
          label: 'GitHub',
          position: 'right',
        },
        {
          href: 'https://github.com/Zozi96/spoor/releases/tag/v0.2.0',
          label: 'v0.2.0',
          position: 'right',
          className: 'navbarVersionBadge',
        },
      ],
    },
    footer: {
      links: [
        {
          title: 'Docs',
          items: [
            {label: 'Introduction', to: '/docs/intro'},
            {label: 'Install', to: '/docs/install'},
            {label: 'Commands', to: '/docs/commands'},
            {label: 'How it works', to: '/docs/how-it-works'},
          ],
        },
        {
          title: 'Project',
          items: [
            {label: 'GitHub', href: 'https://github.com/Zozi96/spoor'},
            {label: 'Releases', href: 'https://github.com/Zozi96/spoor/releases'},
            {label: 'Benchmarks', to: '/docs/benchmarks'},
          ],
        },
        {
          title: 'Blood',
          items: [
            {label: 'Blood language', href: 'https://github.com/anomalyco/blood'},
            {label: 'blood-lang.org', href: 'https://blood-lang.org'},
          ],
        },
      ],
      copyright: `spoor is MIT licensed. Built with Blood, a pre-alpha language by Anomaly. Made by <a href="https://github.com/Zozi96" target="_blank" rel="noopener noreferrer author">Zozimo Fernández (Zozi96)</a>.`,
    },
    prism: {
      theme: bloodSheetPrismLightTheme,
      darkTheme: bloodSheetPrismDarkTheme,
      additionalLanguages: ['bash', 'toml', 'json'],
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
