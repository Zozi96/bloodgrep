export type ChangelogItem = {
  text: string;
  children?: string[];
};

export type ChangelogBlock =
  | {kind: 'note'; text: string}
  | {kind: 'list'; items: ChangelogItem[]};

export type ChangelogGroup = {
  title: string;
  blocks: ChangelogBlock[];
};

export type ChangelogRelease = {
  id: string;
  version: string;
  date?: string;
  url?: string;
  unreleased: boolean;
  intro: string[];
  groups: ChangelogGroup[];
};

export type ChangelogData = {
  intro: string[];
  releases: ChangelogRelease[];
};
