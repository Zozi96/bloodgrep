---
type: file_exists
path: 'mono/.spoor/base.bgi'
exists: true
weight: 1
---

The index at the repo root is the binary mmap index built since
v0.2.0: a cold `spoor index` writes `base.bgi` (`delta.bgi` only
appears later, once the daemon persists edits, so it is not checked).
Before v0.2.0 this grader required the SQLite `index.db`, which the
current binary never creates; it failed every run of the previous
full-suite pass (H-E1 in the 2026-12-23 eval report).
