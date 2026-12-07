# How a stock page gets its numbers, and how to rebuild one

This file exists so a sandbox restart costs a re-run, not a re-derivation. Everything here is a path in this repo or a rule applied to data already in it.

## What the page reads

| Element on the page | Where it comes from |
|---|---|
| Price, change, close date | `data.json` (shipped bars) and `store/CODE.json`, rendered by `ui2026/LivePrice.tsx` |
| Valuation card: peers, quartiles, range | `studies_rest/studies_rest/pb/CODE.json` |
| Which codes have a live page | `studies_rest/studies_rest/pages/index.json` (the ready list, 140 codes) |
| Arabic names on cards | `canonicalNames.ts` (generated from `name_contract.json`, `names_ar.json`, `idx/index.json` and the pb files), `company_names.json`, `ready_names.json`; a store row whose name is the bare ticker is filled at close-build by `scripts/store_name_fill.py` |
| Card text overrides | `card_templates.json`; a row with `templated: true` overrides the pb wording, an emptied row (`templated: false`, `fields: {}`) lets the pb text render |
| Build stamp | printed as `نسخة <stamp>` from the build |

`build.mjs` bundles `main.tsx` with `data.json` and copies a named list of root files plus `store/`, `idx/`, `fairvalue/`, `studies_rest/` into `dist/`. A new root JSON that is not added to that list will 404 on the site.

## The pb rebuild, step by step

1. Panel. Take the sector panel the page declares and drop the page's own code. Developer panel at the 3 December close, as used on EHDR and ELSH: ELKA 0.43, EMFD 0.92, PHDC 1.57, AMER 1.93, TMGH 1.80, ELSH 1.76, OCDI 1.94, ORHD 1.98, EHDR 2.04, OBRI 2.56, ZMID 2.67, HELI 2.48, ROTO 3.40.
2. Rule for a member's multiple: the member's own pb file is the source for its own multiple, computed as `price / bvps.main` at the same close. A panel row that disagrees with the member's file is the thing to correct, never the thing that wins.
3. Quartiles: linear interpolation at p x (n-1) for p = 0.25, 0.5, 0.75 over the panel values, printed to 4 decimals. Store them in `peer_stats` as `n`, `q1`, `median`, `q3` plus `quartile_method: "interpolated at p x (n-1)"`.
4. `peers`: one entry per member, `{code, pb, date, source}`. No `name`, no `value`: names come from the map, not the pb.
5. `multiples`: `low` = q1, `base` = median, `high` = q3, and a `labels` string carrying the same three numbers at 4 decimals plus the price date.
6. `range`: `bvps.main` times each printed multiplier, rounded to 2 decimals. The range numbers must equal book value times the multipliers the page prints.
7. Derived fields: `width_pct` = high/low - 1, `price_marker` from the price against the range, `above_range_flag` and `above_range_pct` / `below_range_pct` consistent with the marker, `as_of` and `price_date` set to the close used.
8. Prose: `headline_ar`, `method_ar`, `basis` and the peer sentence in `lines_ar` are rewritten with the same numbers, same wording, no new claims. Any sentence whose numbers move has to be recomputed, not left behind.
9. `review_status` is emptied on a rebuilt file. A stamp from a reviewer who never saw this build is a false claim; QA's pass becomes the stamp.

## Checks before a rebuilt file is committed

- printed quartiles equal the interpolated quartiles of the stored members, exactly
- `peer_stats` equals the printed multipliers
- range equals book value times each printed multiplier, to the piastre
- `n` equals the member count
- no member carries a `name`
- no doubled percent sign or other formatting artifact from the rewrite
- every key present in the previous file is still present

## After the commit

Read the file back at its sha through the contents API and compare it to the local copy; then open the live page with a cache-busting `?r=` value and read the build stamp, the range and the subline. A page that has not changed its stamp has not been deployed yet.

## Reading a peer row (three rules, learned the hard way)

- A row's `date` field is not its source date. Rows dated `2026-12-03` whose `source` string says "26 Nov bar" carry 26 November values: read the source string, not the date. When a table prints two values for the same multiple on the same day, read the source strings before anything else.
- A member with no book in its own file cannot arbitrate its own multiple. The member's pb file decides only when it carries its own `bvps.main` (P/B) or `eps.main` (P/E). Where it carries neither — the banks keep the book only in the `basis` prose, and EFIC, EGCH, IEEC, ISMA, ORHD, MFPC and CCRS carry no book at all — the row is context only, stays out of the quartile membership, and no range may depend on it until the book is read from the statements.
- A table whose implied prices (stored multiple times the member's book) match no close on any recent session is not stale, it was built on a different book. Rebuild it from the member files.

## Two ranges on one page (read this before you compare a page to a file)

- The **study range** is a live object: `studies_rest/studies_rest/pb/CODE.json` -> `range` (low / base / high) and `multiples`, printed in the headline and the study tabs. The invariant in this recipe applies to it: book value times the printed quartiles equals the printed range.
- The **range line on a stock page** is a frozen record: `ui2026/RangeCard.tsx` -> `LegacyRangeLine` reads `range_score_ledger.json` only, and prints the range as published, with its publication date, the price at that date, the confidence note and the 20-session scoring promise. It never reads the pb file.
- So one page can print two ranges that disagree, each carrying its own date, and neither is wrong. "The number on the page matches the file" is the invariant for the study range only. Never test the ledger line against the file: 106 of 225 published ranges differ from the current file, which is what a frozen record is supposed to look like.
- When a range line has to come off a page, suppress the printing and keep the record: the ledger entry keeps its date, its status and its scoring.

## Deferred: a fund card (EGREF)

EGREF is صندوق المصريين للاستثمار العقاري (Egyptians Real Estate Fund, ISIN EGS694B1C017). What trades is the fund's certificates, not a company's shares, so it stays on the bare ticker in the store and has no page. Naming it is the easy half; presenting it is not a data fill, and this note exists so the next attempt does not start by looking for a name.

Four published figures a fund card would carry in place of the earnings blocks:

- the value of the properties the fund holds
- net asset value per certificate
- the certificate's price against that NAV, as a premium or a discount
- distributions per certificate

What the current card cannot produce: مالي in the company sense (sales, profit, EPS), مكرر الربحية, the peer comparison (a fund's peers are other funds and the store holds no other fund), and the price-on-book-value range, which is built on book value per share and a panel of loss-making companies. A fund valuation has to run on NAV instead.

What is reusable: the shell, meaning the page, header, footer, sources, the "unavailable with a real reason" lines and the review flow. What is not: the content blocks and the valuation basis. That makes it one new card variant, not a rebuild of an existing one.

Sources: https://egx.news/ar/stock/egyptians-real-estate-fund and https://esthmr.com/company/EGREF . The 03/12 close on that page, 21.65, is the same price `store/EGREF.json` carries, so the ticker's data is not in question, only its presentation.
