# Field rules: what a reader-facing sentence may be derived from

## sector is a filing bucket, industry is the business

Stated 28 December 2026, after BONY's ROCE refusal opened with «بنك» on a code whose own record names it بنيان للتنمية
والتجارة and whose industry field is Real Estate Development.

**THE TAXONOMY STAYS, AND EVERY WRITER READS `industry`, NOT `sector`.** A sentence about what kind of business a
company is must come from `industry`. `sector` is a filing bucket: in fundamentals.json all 17 codes with industry Real
Estate Development carry sector Finance, so "Finance" there means "filed under financials in this taxonomy", not "bank".

Why a rule and not seventeen edits: changing BONY's sector alone would have made it the only developer filed elsewhere
and left the mechanism that produced the sentence exactly where it was. The mechanism was a writer reading `sector`.

Known readers of `sector` in the tree at the time of writing, and what to do with each:

- `peer_compare.py` builds peer-group labels a reader sees from `sector` - for example a code labelled with a sector name
  in its group. A label that tells a reader what kind of business this is must come from `industry`; the peer *grouping*
  may keep using `sector` where the group really is the filing bucket.
- `scripts/fundamentals.py` passes both `industry` and `sector` to `template()`. Whatever that template prints to a
  reader must be decided by `industry`; `sector` may only select a template where the sector is unambiguous (a bank is
  filed as a bank).

Anything else that derives a reader-facing word from `sector` alone is a defect of this class: a field nobody checked,
driving a sentence a reader believes.
