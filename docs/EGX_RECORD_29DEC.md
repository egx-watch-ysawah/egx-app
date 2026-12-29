# Record, 29 December 2026 — three things the tree cannot tell the next publisher

Written by the publisher task agent at 10:31 Cairo, before closing out the 10:16 run. Facts only; nothing here has been pushed.

## 1. The NIPH guard failure is a WRITER fault, not NIPH data

- Guard: `scripts/band_page_guard.py . --check`. Today it reports 13 hits against a baseline of 11.
- The two new keys are `NIPH|NIPH.json|/fin_items_ar[3]/tap_ar/mean_ar` and `NIPH|NIPH.json|/fin_items_ar[5]/tap_ar/mean_ar`.
- They are produced by `scripts/apply_fin_arrows.py`: it defines `mean_ar` as "the entry's own `mean`, first sentence" (docstring line 16, written at line 167) and copies it onto the page without asking whether that code's card withholds its band. NIPH's card does withhold its band.
- The two `mean` keys it copies from are already on the baseline. The writer duplicated a hit; it did not discover a new one.
- The fix belongs in the writer (skip `tap_ar` for a code whose card withholds a band, or skip it when the mean it would copy quotes one), not in NIPH.json. Scheduled on the 11:00 Cairo NIPH wake.

## 2. The four sentence_ar entries did NOT clear, and the baseline note promising they would is false

- `scripts/band_page_baseline.json`: `landed: 2026-12-22`, `empty_by: 2026-12-29` (today), `baseline_hits: 11`, and 11 keys.
- Its note says `mmc_refresh.py` rewrites «النطاق المعروض» to «النطاق اللي كان معروض» for AIFI, AMES, MENA and SDTI, "so those four clear on that run without an edit here".
- The rewording HAS landed: all four sentences now open «النطاق اللي كان معروض …».
- All four still hit the guard today. Two possible causes, not yet separated: (a) the guard matches something other than that phrase, or (b) the sentence still carries a withheld bound further in.
- Settling which is the next step; the note gets corrected in place, not deleted.
- The baseline date does not move by default: either the 11 clear, or the date moves with a written reason naming each of the 11 that did not clear and why.

## 3. The range-block page count: the unnamed class is named, and the true number is 122 -> 136

`RangeLine` (ui2026/RangeCard.tsx:274) returns null when the code is in HELD_LINE, OR `guarded(code)`, OR `isRemoved(code)`. A page renders a range block only when its `fairvalue/ranges_slim.json` row has `status: "range"` AND the code passes all three filters AND the code has a page file in `studies_rest/studies_rest/pages/`.

- TRUE count: fifteen held = 122 pages; fourteen off (HELD_LINE=['AJWA']) = 136 pages. +14, and the 14 are exactly ASCM EFIH ELEC ENGC ETEL FWRY GBCO JUFO MCQE ORWE PRDC SEIG SWDY TANM.
- The uncommitted comment in `ui2026/RangeCard.tsx` claims 144 before / 158 after. Those are 22 higher on both sides, and the 22 is a named class: the codes in `valuationGuard.ts` GUARDED_CODES whose ranges_slim row still carries `status: "range"`. They never render a block, because RangeLine returns null for them first. A count that skips the guard filter counts them; the render does not. The 22: AALR ADRI AMII ARAB CPME CRST DOMT DTPP EOSB GRCA GSSC HBCO ICID INEG KWIN MMAT MOED MOIN NARE NIPH SCFM UTOP.
- Separately, two codes carry a range with no page file at all: AFDI and BQDC. A count that does not filter on the page files is 2 higher again (124 / 138).
- So: 144/158 = no guard filter, no page filter. 124/138 = guard filter, no page filter. 122/136 = both filters, which is what a reader can actually reach.
- The comment's numbers should be replaced with 122/136 before that file is committed.

## State of the batch when the run closed

- Item 1 (readers' reproduction test): done and reported. Readers sound, input unreadable (ADCI's PDF text layer carries none of its own figures; AMER's 18 MB PDF has no text; DSCW's extraction is the accounting-policy notes). foudalens.com answers a Cloudflare interstitial to plain fetches after the first three, so 18 of 21 URLs were not tried. 6 of the 27 records cite a source that cannot be opened (5 point at `reader2/pdfs/<CODE>.pdf`, which does not exist; ALCN cites a sentence). Do not wire the readers.
- Item 2 (HELD_LINE sweep): range-block counts measured (above). Still owed: the P/B no-price count, the push, and the served build string.
- Nothing was pushed in this run. The tree carries one uncommitted change: `ui2026/RangeCard.tsx` HELD_LINE = ['AJWA'].
