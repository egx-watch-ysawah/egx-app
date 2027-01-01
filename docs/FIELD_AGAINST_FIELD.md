# A field that describes another field must have something that reads both

Written 1 January 2027, after a night in which five separate faults turned out to be the same
fault: a field was trusted because it was written, and nothing ever compared it to the thing it
described.

| The field | What it claims | What read both | What it found |
| --- | --- | --- | --- |
| `status` | this record is refused | `test_refused_holds_no_value` | four records carried a numeric roce or fcf under status refused - AIH, AMPI, ALUM, ARCC - and none of them at limb level, so a limb-level check missed all four |
| `period_months` | the period the figures cover | `test_period_filing_check` | AMII said six months in its period string with `period_months` 9; EASB and NEDA ended 2026-09 while their latest filing ends 2026-06 |
| `basis` | consolidated or standalone | the join's document rule, and the reader's manifest | FNAR, GIHD, ISMA, GRCA: the record and the reader disagree, and in three of the four both sides cite the same file |
| a note's prose | the figures it explains | nothing, until now | AIH's note said 1,626.1 where the page prints 1,636,093,864, 400.2 where capital employed is 410.2, minus 36.8 where it is minus 36.0, and called 338.4m of bank repayments dividends. AMPI's going-concern warning carried a 5,773,117 gap where the auditor and the balance sheet both say 5,239,118 |
| `correction_why` | the URL the figure was read from | `scripts/link_check.py --shape` | two of them were truncated mid-path, so the source could not be opened at all |

## The rule

For every record, every field that makes a claim about another field should have something that
reads both. Not every field - that would be absurd - but the ones where a disagreement is possible
and silent:

- status against value
- period against period_months
- basis against the document
- a note against the figure it explains
- a URL against the page it names

## What this rule is not

It is not a demand that the two agree. A disagreement can be correct - a record may honestly hold a
prior period, a peer, a different measure. The rule is that a disagreement must be *seen*, and then
settled by the document rather than by either side's prose. Our page, our note, our record and our
basis lines are our own words; the title page, the notes sentence and the heading are the
company's.

## The two shapes of fault this rule keeps finding

1. **A component present, wired and reporting, that cannot do what its name promises.** The caption
   carried `text-align: left` in an rtl page; the three-caption check read the text and not the
   placement and reported green. A counter could not tell two states apart. A refusal reason named
   a missing statement that was in the scan at pages 10 and 11.
2. **A number that came from prose.** ALUM's 29,476,323 came from a sentence in our own drawer note
   and ARCC's 1,669,642,139 from arithmetic in our own note; neither record has a statement address
   or a page number, and no document was ever opened for either. The field was well formed, so a
   guard on the field would never have caught it. A number that came from prose is not a number we
   computed.
