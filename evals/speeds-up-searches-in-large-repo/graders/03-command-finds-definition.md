---
type: llm
focus:
  source: file
  path: howto.md
weight: 1
---

PASS if howto.md gives a concrete bloodgrep search command that finds the export class InvoiceLedger definition in mono/packages/billing/src/ledger.ts without matching its usage or import in mono/packages/users/src/uses.ts (for example searching mono with a specific pattern such as 'class InvoiceLedger', or searching mono/packages/billing).
FAIL if howto.md omits a bloodgrep search command, uses invalid option syntax (such as --flag=value), or gives a pattern against mono that matches both ledger.ts and uses.ts (such as bare InvoiceLedger on mono).
