# How a stock page gets its numbers, and how to rebuild one

This file exists so a sandbox restart costs a re-run, not a re-derivation. Everything here is a path in this repo or a rule applied to data already in it.

## What the page reads

| Element on the page | Where it comes from |
|---|---|
| Price, change, close date | `data.json` (shipped bars) and `store/CODE.json`, rendered by `ui2026/LivePrice.tsx` |
| Valuation card: peers, quartiles, range | `studies_rest/studies_rest/pb/CODE.json` |
| Which codes have a live page | `studies_rest/studies_rest/pages/index.json` (the ready list, 140 codes) |
| Arabic names on cards | `company_names.json`, `canonicalNames.ts`, `ready_names.json` |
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
