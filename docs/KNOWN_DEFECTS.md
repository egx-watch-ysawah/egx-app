# Known defects

Written by the publisher, newest first. One entry per defect that is real, reproducible and not yet fixed, with the date it was found and the thing that proves it. An entry leaves this file when it is fixed, and the commit that fixes it says which entry it closes.

Every count in this file says whether it measured a page a reader sees or a renderer's output. They are not the same thing, and this file got that wrong once.

## 2026-12-10 — A value written in a shape the reader of it cannot see

`scripts/pages_price_sync.py` recomputes a card's market cap only when the sentence carries the string "مليار جنيه" with that exact phrasing. DSCW's line reads "القيمة السوقية 3.99 مليار (1.39 ضرب 2.68 مليار سهم)", which never matches, so the cap stayed at the 1-2 December price of 1.49 while the price fell to 1.39. Of the 124 cards carrying a price and a share count, DSCW is the only one the sync cannot reach and the only one wrong.

This is the third instance today of one failure: a value written in a shape its own reader cannot see, the other two being the guarded cards whose published sentence the app discards and the withdrawn cards whose method sentence still narrates the band. The second half of the fix belongs to the frozen-card-line work: when the sync cannot match a sentence it must say so, not leave the old number standing, so the next one of these fails loudly instead of quietly.

## 2026-12-10 — Two rows, one commit, because the editor writes one file at a time

ZEOT's re-cut and VALU's withdrawal share commit 270a4d95 in `fairvalue/ranges.json`, and their `ranges_slim.json` rows share 3767cfc3. Nothing is missing: the desk's two patches each touch that one file, and the web editor commits one file per commit, so both rows went in together. ZEOT's caveat typo is in the same commit as its re-cut for the same reason. Read this before hunting for a commit that does not exist.

## 2026-12-10 — The build writes sentences the page will not show, and the guard replaces instead of annotating

`valuationGuard.ts` line 3 holds `GUARDED_CODES`, 48 codes, with the comment "Closed local pilot contract". It was added on 1 Dec 2026 in `ea2768e9`, whose message is one line and carries no reason. Its data source is `status_projection.json` (`as_of` 2026-12-01): 34 `dto_codes` plus the codes that have no row in `market_multiple_cards.json`. That file's own `ownership` block says the DTO is authoritative for a code with a row and the projection is a label only for a code without one.

`multiples.ts` does not follow that. Lines 107, 113, 168 and 306 return `safeLegacy(d)` for every guarded code except UTOP, which replaces the card outright: `headline_ar` becomes the generic review line, `price` and `range` become null. So the guard does not annotate a card, it substitutes for one, and the sentence the build wrote into that card is written for nobody.

What a reader actually sees, checked on the live site on 10 Dec at build 09:52, five pages read directly:
- 11 guarded codes have a `hold_only` row whose `sentence_ar` is a dated, sourced reason, and the page shows it: AALR, ACAMD, ADRI, AMPI, CAED, DGTZ, EALR, LUTS, MOIN, NIPH, TYCN. Read on a page: ADRI, CAED, MOIN. The other eight were not read before this entry was written.
- 9 guarded codes carry a sourced label in `status_projection.json`, and the page shows it: AMER, GPIM, ICID, IDRE, NHPS, SUGR, OCPH, PHGC, SCFM. Read on a page: AMER.
- 15 guarded codes have a DTO row whose state is `market_multiple` but whose `sentence_ar` is empty, and no projection label. These print the generic "under review" line with no date and no path out: AFMC, AIFI, AMES, AMII, BIOC, CPME, DOMT, INFI, MENA, MMAT, MOED, SDTI, SNFC, VERT, ZEOT. AIFI and BIOC verified live; the rest by the same code path.

Correction of record: this was first reported as 39 pages printing the review line, counted by calling `fillTemplatePb` directly and never opening a page. The number is 15. A renderer's output is not a reader's experience, and the count that matters is the one taken from the page.

So the defect is not that the app holds 48 codes. Where a reason exists the app is right and the build's sentence is wrong: for CAED the build publishes "above the range by 1679%" from inputs its own DTO calls not sensible. The defect is the 15 with no reason, and the implementation that discards a published sentence to print a generic one in its place.

## 2026-12-10 — Two renderers, one template grammar, and the reader sees the one that was behind

`scripts/card_templates.py` writes the card text at build time. `multiples.ts` re-renders the same templates in the browser at draw time. They do not agree, and the one a reader sees is the one that was behind.

Two disagreements, both found today by rendering all 169 templated cards through both renderers and comparing:

1. Slot precision. `{low:2}` and `{high:2}` print differently: the build keeps the value's own precision and pads to the slot (`13.30`, `0.5441`), the app prints exactly the slot's decimals and drops the trailing zero (`13.3`, `0.54`). On a card whose bound is `0.5441` that is a different number in the last digits, on a card nobody is looking at.
2. The `notnear=` condition. The build understands it; the app does not, and fails closed (`multiples.ts` line 166: unknown tokens are `bad_template`). Four cards use it (ARCC, AREH, FWRY, JUFO), so at any price inside their range the app cannot render them at all and leaves the stored sentence standing. They read correctly today only because the build wrote them today; tomorrow their sentence stops following the price.

Proof, 2026-12-10, every templated card with a price, both renderers, the card's own price as the input: 114 render identically; 13 differ only in slot precision; 37 show the app's review/hold placeholder where the build wrote a price sentence (a separate gate, not a formatting fault); 1 (UTOP) takes a different branch.

Order of work: precision first, then the token, both before a close. After both, the invariant is one sentence: the app renders what the build wrote, character for character.

## 2026-12-10 — Editing a file too large to replace whole

A script file passed to the browser is capped at 262,144 bytes, so a whole-file replace cannot carry a file like `fairvalue/card_templates.json` (436,325 bytes). Do not try: the edit silently never runs and the hour is gone.

Do this instead. Open the editor page, read the buffer with `view.state.doc.toString()`, find the row by its key, bound the window at the next row key, check each string you intend to change appears exactly once inside that window, dispatch only those ranges, then hash the **whole buffer** and compare it with the sha256 of the locally edited file. Submit only on an exact match. Proof: GBCO's row, 2026-12-10, whole-buffer sha256 `6e27364c7780f62ee1f32fe0c6a1c8599e83d6de58d014ccfcd21709e358e622` matched the local file before the commit went in.

## 2026-12-10 — Three page states that read alike unless you name the route

A study page is drawn from the card, so the page and the card can disagree in two directions, and the app has a different sentence for each state:

1. `#/s/CODE` — the page. Renders the study from the card.
2. `#/CODE` — a bare code. The app only knows `#/s/CODE`, so it answers «اللينك ده مش معروف عندنا». This is not a missing page; it is the wrong address.
3. `#/s/CODE` on a code with no store row at all — «اللينك ده قديم أو الصفحة اتشالت». SIDC and EEPM answer this. CME joined them on 2026-12-10: its list badge reads ready while the page says the page is gone.

Read a missing page off the bare route and it looks like state 3, which is how three existing pages were reported as absent on 2026-12-10. The check, every time: open `#/s/CODE`, quote the sentence the page gives, and name the route in the report. A bare code and a code under `/s/` are different addresses.
