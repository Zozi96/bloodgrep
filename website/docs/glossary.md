---
sidebar_position: 9
description: "spoor's domain vocabulary: Query, Required Text, Index, Nomination, Scan, Budget, Code Graph and Session."
---

# Glossary

<Terms>
<Term name="Query">

A compiled pattern (regex or `-F` literal) plus its rules
(case sensitivity, whole word).

</Term>
<Term name="Required Text">

The literal runs of 3+ bytes that must appear in
every match of a Query. Their trigrams are what the Index can look up.

</Term>
<Term name="Index">

The pair of binary segments (`base.bgi` + `delta.bgi`), in your user cache
or in `<repo>/.spoor/`, storing paths, mtimes, sizes, and trigram
postings. It stores facts, never verdicts.

</Term>
<Term name="Nomination">

The candidate set the Index produces for a Query.
Nomination only rules files out; every nominated file is verified
against live content before a match is reported.

</Term>
<Term name="Scan">

A full parallel walk + search with no Index involved. Used
for unindexed repos and for scopes the Index does not cover;
always declared on stderr.

</Term>
<Term name="Budget">

The token cap on rendered output (default 2,000 tokens at
4 bytes per token), alongside per-file (5), per-search file (30), and
line-length (180 chars) caps. `0` means unlimited for each.

</Term>
<Term name="Code Graph">

Definitions, imports and calls (`graph.bgi` + `graph_delta.bgi`), built
with the Index and read from the text, with no model involved.

</Term>
<Term name="Edge Confidence">

How sure an edge of the Code Graph is: `import_resolved`,
`scope_resolved`, or `name_match` when only the name agrees.

</Term>
<Term name="Session">

One agent's conversation, as far as the daemon knows. Lines it was already
sent, and that have not changed, come back as short references.

</Term>
<Term name="Dangling Reference">

Something that still refers to a deleted file, or to a Definition that was
removed or renamed.

</Term>
</Terms>

Architecture decisions are recorded in the repo's ADRs:
[ADR-0001 modular layout](https://github.com/Zozi96/spoor/blob/main/docs/adr/0001-modular-layout.md),
[ADR-0002 binary index and daemon](https://github.com/Zozi96/spoor/blob/main/docs/adr/0002-binary-index-and-global-daemon.md),
[ADR-0003 agent integrations](https://github.com/Zozi96/spoor/blob/main/docs/adr/0003-agent-integrations.md),
[ADR-0005 output, ranking and sessions](https://github.com/Zozi96/spoor/blob/main/docs/adr/0005-agent-output-contract-and-ranking.md),
[ADR-0006 code graph and edits](https://github.com/Zozi96/spoor/blob/main/docs/adr/0006-v03-architecture-and-roadmap.md),
[ADR-0007 hooks](https://github.com/Zozi96/spoor/blob/main/docs/adr/0007-hooks-that-do-not-decide.md).
The full vocabulary is in
[GLOSSARY.md](https://github.com/Zozi96/spoor/blob/main/GLOSSARY.md).
