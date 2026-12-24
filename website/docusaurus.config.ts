import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const config: Config = {
  title: 'bloodgrep',
  tagline: 'Indexed code search built for coding agents. Written in Blood.',
  favicon: 'img/icon.svg',

  future: {
    v4: true,
  },

  url: 'https://zozi96.github.io',
  baseUrl: '/bloodgrep/',

  organizationName: 'Zozi96',
  projectName: 'bloodgrep',

  onBrokenLinks: 'throw',
  onBrokenAnchors: 'throw',

  headTags: [
    {
      tagName: 'meta',
      attributes: {
        name: 'color-scheme',
        content: 'dark',
      },
    },
    {
      tagName: 'meta',
      attributes: {
        name: 'theme-color',
        content: '#0a090a',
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
    'https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700&display=swap',
  ],

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          sidebarPath: './sidebars.ts',
          editUrl: 'https://github.com/Zozi96/bloodgrep/tree/main/website/',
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
      disableSwitch: true,
      respectPrefersColorScheme: false,
    },
    navbar: {
      title: 'bloodgrep',
      logo: {
        alt: '',
        src: 'img/icon.svg',
      },
      items: [
        {type: 'docSidebar', sidebarId: 'docs', position: 'left', label: 'Docs'},
        {to: '/docs/benchmarks', label: 'Benchmarks', position: 'left'},
        {to: '/docs/integrations', label: 'Integrations', position: 'left'},
        {
          href: 'https://github.com/Zozi96/bloodgrep',
          label: 'GitHub',
          position: 'right',
        },
        {
          href: 'https://github.com/Zozi96/bloodgrep/releases/tag/v0.2.1',
          label: 'v0.2.1',
          position: 'right',
          className: 'navbarVersionBadge',
        },
      ],
    },
    footer: {
      style: 'dark',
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
            {label: 'GitHub', href: 'https://github.com/Zozi96/bloodgrep'},
            {label: 'Releases', href: 'https://github.com/Zozi96/bloodgrep/releases'},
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
      copyright: `bloodgrep is MIT licensed. Built with Blood, a pre-alpha language by Anomaly.`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ['bash', 'toml'],
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
