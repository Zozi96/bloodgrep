---
type: regex
target:
  source: file
  path: files.txt
pattern: '^(?:\./)?svc[0-9]{2}/mod_[0-9]{3}\.py[ \t]+[0-9]+[ \t]*$'
flags: m
match: "count:64"
weight: 1
---
