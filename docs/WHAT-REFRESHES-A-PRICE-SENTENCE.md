# What refreshes a price sentence, and what nothing watches

Written 14 December 2026 against origin/main 5824f097, at Main's request. Three lists, and the third is the one that matters.

## 1. Refreshed at draw time, in the browser

`multiples.ts`, `MULT_PILOT = ['UTOP']` and `piloted(code)` gate every entry point, so exactly one code is rewritten:

- `applyMultipleFor(code, page)` - walks every string through `rewriteText(s, m, bv)`, replaces the study's stored price with the live multiple's price, recomputes each percentage, and rewrites `market_price` / `market_assumption` to the store close with the close date and source.
- `repricePb(d, m, bvps)` - the pb card: price, position against the band, and the numbers printed next to the price. Returns status ok / none / edge / unreconciled, and `left` names what it could not reconcile.

Every other code returns its page and card unchanged by design: the comment above `MULT_PILOT` says the string slots are not templated yet, so the pilot exists to keep one page honest until they are.

## 2. Refreshed by the build, step 5 of close-build.yml

Step 5 runs no node at all. Eleven Python scripts, in this order:

1. `pilot_peer_reprice.py` - peer multiples from the new close for every enabled stock
2. `ranges_reprice.py` - ranges
3. `band_guard_below.py --write` - a band whose low bound sits three times the market price loses the band on its row
4. `pb_reprice.py` - the pb cards
5. `pb_restore_lines.py` - lines the reprice kept
6. `band_text_sync.py` - a sentence quoting the band follows the band the card now prints
7. `rights_range_sync.py` - pending rights-issue ranges
8. `range_withdraw.py` - a card prints no band the plan row no longer carries
9. `sensitivity_price_sync.py` - «والسعر عليها X مرة» in the pb sensitivity label
10. `headline_price_sync.py` - the card headline «السعر X»
11. `headline_guard.py` - withdraws a position claim the live price contradicts (reports, never fails)

So the build keeps the CARDS' prices current, including the headline and the sensitivity line, and does not touch page prose.

## 3. Refreshed by neither

Page prose in `studies_rest/studies_rest/pages/<CODE>.json` that carries a price inside a sentence. Counted by matching `السعر` followed by a digit in every page file:

**119 pages** carry a baked price sentence. UTOP is the only one refreshed at draw time. The other **118 are refreshed by nothing**: their sentences keep the price of whichever session they were written in, and no build step, script or test looks at them. P9 is the only watcher anywhere and it watches UTOP alone.

The 119: ADIB AIH AMII AMOC APSW ARAB ASPI ATLC BIGP BINV BIOC CANA CCRS CEFM CICH CIEB CIRA CNFN COMI CPCI CPME CRST CSAG DGTZ DOMT DTPP EASB EBSC ECAP EDFM EEII EGBE EGSA EGTS ELEC ELNA ELWA EMFD EOSB FAIT FAITA FNAR FTNS GDWA GIHD GMCI GRCA GSSC GTWL HALN HDBK HRHO ICID IFAP INFI IRON ISMQ KABO KWIN KZPC LCSW MAAL MASR MBEG MBSC MENA MHOT MILS MIPH MMAT MOED MOIL MOIN MOSC MPCI NAHO NARE NCCW NEDA NHPS NINH NIPH OCPH ODIN OFH OIH OLFI ORAS ORHD PHAR PHGC POUL PRMH QNBE RACC RAKT RKAZ ROTO RUBX SAUD SCEM SCFM SDTI SEIG SPIN SPMD SVCE TALM TAQA TWSA UBEE UEFM UPMS UTOP VALU VERT WCDF WKOL ZEOT

## What follows

A code in the third list is a page whose prose ages silently. The size is 118, not one, and the shape of the fix is the one UTOP already pilots: template the string slots so a price sentence renders from the price field, then widen `MULT_PILOT` code by code with P9 watching. Nothing in this record is a proposal to hand-edit 118 pages.

## Status of the fix, as of 14 December 2026

The silent no-op is being made loud, not right. A patch turns both swallowed catches in multiples.ts into a console line
naming the code and the error; the return value is unchanged in every case, success included. That is a diagnostic: the
failure is readable only by a test that spies on console.error, and by a person reading the browser console. Nothing in
the page, the card or the DOM reports it.

It is enough for the day it was written, because the failure it names sent a reader of the gate to the wrong place. It is
not a fix: the 118 pages in the third list still age silently until their string slots are templated and P9 watches them.
