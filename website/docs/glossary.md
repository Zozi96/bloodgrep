---
sidebar_position: 9
description: "bloodgrep's domain vocabulary: Query, Required Text, Index, Nomination, Scan, Budget."
---

# Glossary

- **Query**: a compiled pattern (regex or `-F` literal) plus its rules
  (case sensitivity, whole word).
- **Required Text**: the literal runs of 3+ bytes that must appear in
  every match of a Query. Their trigrams are what the Index can look up.
- **Index**: the pair of binary segments in `<repo>/.bloodgrep/`
  (`base.bgi` + `delta.bgi`) storing paths, mtimes, sizes, and trigram
  postings. It stores facts, never verdicts.
- **Nomination**: the candidate set the Index produces for a Query.
  Nomination only rules files out; every nominated file is verified
  against live content before a match is reported.
- **Scan**: a full parallel walk + search with no Index involved. Used
  for small unindexed repos and for scopes the Index does not cover;
  always declared on stderr.
- **Budget**: the token cap on rendered output (default 2,000 tokens at
  4 bytes per token), alongside per-file (5), per-search file (30), and
  line-length (180 chars) caps. `0` means unlimited for each.

Architecture decisions are recorded in the repo's ADRs:
[ADR-0001 modular layout](https://github.com/Zozi96/bloodgrep/blob/main/docs/adr/0001-modular-layout.md),
[ADR-0002 binary index and daemon](https://github.com/Zozi96/bloodgrep/blob/main/docs/adr/0002-binary-index-and-global-daemon.md),
[ADR-0003 agent integrations](https://github.com/Zozi96/bloodgrep/blob/main/docs/adr/0003-agent-integrations.md).
