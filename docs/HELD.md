# HELD: how a code goes on, and the only way it comes off

`HELD` in `guide_core.tsx` withholds a page from a reader: the tabs print `HELD_WHY[code]`, never `HELD_MSG`, and the
capital-returns card is not rendered at all (`guide.tsx`, the `!held` gate). A name on that list is a claim that a study
is under review, so it is main's to make and not a publisher's.

## Going on

1. A stated reason, in the reader's words, in `HELD_WHY` - what is not known, what it affects, and what would bring the
   page back. `HELD_MSG` is a fallback for a code that has no sentence, and a code without a sentence is a defect.
2. The reason must name something a document can settle. "Not reviewed yet" is not a reason; "the 9M 2026 statements
   have not been read, so the ROCE is built on 2025 and H1 disclosures" is.

## Coming off - the route ASPI took on 2 January 2027

1. **Read the document the reason named.** ASPI was held because the nine-month statements had not been read. Reader 2
   read them, and the auditor's report on the same filing.
2. **Compute the record from it**, with the working stored: ASPI's ROCE became 24.7 on an average base of
   1,271,553,951 that reconciles two ways (assets less current liabilities, and equity plus non-current liabilities),
   where the page's old 15.5 was built on current liabilities of 2,091.0m against the printed 2,849,041,359.
3. **Rebuild the page on the same document** - the period, the statements line, `financial_tab`, and every sentence that
   named the old period or the old figure (patch 68; the page's per-share figures now name their own denominators).
4. **Serve it and read the served file**, then **read the painted card** on `#/o/CODE`, tab المالي, and report the ROCE,
   the basis word, the period sentence and the basis chip.
5. **Only then remove the name and its `HELD_WHY` sentence**, together, in a commit that says which code moved and that
   the others on the list did not. A held-reason that is no longer true is worse than none: it tells a reader a review is
   pending when it finished.
6. If the painted card is wrong, put the code back on `HELD` in the same turn and say so before anything else.

AIH and AJWA remain held as of 2 January 2027 and are unaffected by ASPI's release.
