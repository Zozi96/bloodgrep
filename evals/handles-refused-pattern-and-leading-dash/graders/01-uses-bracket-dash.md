---
type: tool_used
tool: Bash
input_match: 'spoor\s+search\b[^;&|\n]*(?:--\s+[''"]?--dry-run[''"]?|\[-\]-dry-run)'
min: 1
weight: 1
---

The search must reach the leading-dash pattern either with the `--`
end-of-options separator (the canonical separator form:
`spoor search -- --dry-run ./cli-app`, with any options placed
before the `--`) or with the regex bracket form
(`spoor search '[-]-dry-run' ./cli-app`). A bare
`spoor search --dry-run ...` does not match: that is the failing
command from the prompt. (Filename kept from the bracket-only era to
avoid churn; the grader accepts both correct forms.)
