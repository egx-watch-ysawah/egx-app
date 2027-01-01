# period_fix was a patch, not a check

Written 1 January 2027, because a future reader will otherwise find three corrected records and assume something has
been watching.

## What period_fix is

A one-off edit to three records in `fairvalue/capital_returns.json`, made on the night of 31 December 2026:

- AXPH `period_months` 12 -> 3, where the period string already said three months
- CFGH `period_months` 6 -> 9, where the string already said 9M
- TALM restated to its own year end, "FY to 31 Aug 2026 (FY ends 31 August)"

It fixed what a person had noticed. It ran once. Nothing about it runs again, and nothing in the tree before
`scripts/period_filing_check.py` compared a period string to anything.

## What that cost, in evidence rather than in principle

Two records carry the same shape of disagreement today, both found while writing the check:

- **AMII**: period "six months to 30 Jun 2026" with `period_months: 9`. Exactly the shape period_fix corrected twice.
- **SDTI**: the card said "six months to 30 June 2026" while the latest filing is nine months ended 30 September 2026.
  SDTI is not one of the 89 records, so a sweep scoped to that file could never have seen it.

## The difference that matters

A patch that ran once and a check that runs every time are different objects. `scripts/period_filing_check.py` is the
check, and it has two halves: a record against its own months, and a record against the latest filing in
`fairvalue/statement_addresses.json`. Its half B has an empty population until the address file covers the records'
codes, and it says so instead of printing a pass.
