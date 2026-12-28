# The five conversion rules, and how far a check can go with them

Agreed 27–28 December 2026. The page is the card page a reader opens from the list (`/o/CODE`), not the study
page: that is the surface he looks at, and it is where the ROCE and free-cash-flow numbers went. "All five things
on one page" means on that page. Anything of the five that lives only on the study page has to move to the card
page or be repeated there.

## The rules

1. **A number appears once.** If it is drawn as a shape - a bar, a chip, a figure - no sentence in the same block
   repeats it. The shape carries the number; the sentence says what it means, not what it is.
2. **Every number has an arrow beside it** opening three one-line answers: what it means, what it affects, what it
   is compared with. One line each, never a paragraph.
3. **Absence is a cut chip with a one-line reason**, never an apology paragraph.
4. **A comparison names its period in words** - «9 شهور 2025», «31 ديسمبر 2025» - or says plainly that we hold no
   peer figure.
5. **Never «أعلى» or «أقل» on their own**, with no reference.

## What is measured, and against which file

The card page for a code is built from `studies_rest/studies_rest/pb/CODE.json` and, where the code has one,
`fairvalue/capital_returns.json`. `scripts/card_page_prose_check.py` reads exactly those two and nothing else, so
a count it prints is a count of those files. It is reports-only: exit 0 whether or not it finds anything.

What each rule can decide mechanically, and what it cannot:

| Rule | Decided | Not decided |
| --- | --- | --- |
| 1 | a numeric field and a sentence in the same block carrying the same figure | whether the figure is drawn as a shape on the rendered page, which needs the renderer |
| 2 | nothing per number | the arrows are `<Ex>` in `explain.tsx`, used six times in `screen_stock.tsx`: the same six blocks on every page, and nothing beside any other number. A per-number count needs a rendered page. |
| 3 | an absence sentence longer than one line, or one carrying apology wording | whether a shorter one is a cut chip or a sentence |
| 4 | a comparison phrase with a number and no period token | whether the period named is the right one |
| 5 | «أعلى»/«أقل» with no «من» or number within 30 characters | whether the reference given is the right one |

The counts in a report from this script are counts under these implementations, not a judgement of the page.
