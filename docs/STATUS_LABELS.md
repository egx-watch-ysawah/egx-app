# Why a ready code shows no valuation, and what to check before building its card

A code being in the ready list means its page is built. It does not mean there is a valuation to show. The rule that decides between the two is the one the owner set: **accuracy ahead of coverage, and never show a number we cannot stand behind.** A card that prints no number and says why is a finished card. A card that prints a number nobody can defend is a defect, however good it looks.

This file records the six codes that were showing one generic sentence until 7 December 2026, why each has no valuation, and the order to check a code in before anyone builds its card.

## What the reader actually sees, and where the sentence comes from

Checked on the live site on 7 December 2026. Three different surfaces, and only one of them was the generic line.

| Surface | What renders | Where the sentence comes from |
|---|---|---|
| Valuation row, `state: hold_only` | the study card, with the row's own sentence | `sentence_ar` in `fairvalue/market_multiple_cards.json`, verbatim |
| Valuation row, `state: market_multiple`, code not UTOP | the notice, no figures | `displayCard` in `valuationGuard.ts`: the row's own `sentence_ar` is **discarded** and the generic `scopeReason` is printed |
| No valuation row | the notice | `noRowSentence`: `STATUS_LABELS`, else `NOROW_REASON`, else the generic line |
| A study in `studies_rest/pb/` with no row | the full study card, band, peers, its own sentence | the study file and `card_templates` |

Two consequences worth knowing before writing a label:

- **Filling `sentence_ar` on a `market_multiple` row does nothing for a code that is not UTOP.** `displayCard` replaces it with `scopeReason` whatever it says. The field that changes what the reader sees for those codes is the one this patch adds: a per-code reason in `STATUS_LABELS`, printed in place of the generic line.
- **A code with no valuation row but a live study already explains itself.** HBCO and MAAL render full study cards with a band, a peer table and a sentence about their own basis, and OCPH did until its band was withdrawn on 7 December. Writing them a label saying no valuation is shown would be false about what the page does.

## The six codes on a label, 7 December 2026

Each label states the limitation in the data only. None of them claims anything about the company's prospects, about the price being wrong, or about what the shares are worth.

| Code | Short label | Why there is no valuation | What would flip it |
|---|---|---|---|
| AMER | الربح متجمع من ملخصات أخبار ونصيب مساهمي الأم مش مفصول | TTM EPS assembled from news summaries; parent-attributable profit cannot be separated; share count from market data, not the statements | Statements giving attributable profit and a share count from the filing |
| GPIM | الشركة أصغر بكتير من المطورين المقارنين وربحها من فايدة الودائع | One rented investment property is the main revenue; deposit interest (4.7m) exceeds pre-tax profit; the study says the company is much smaller than its eleven-developer set | A valuation built on the property and the deposits, not a developer P/B |
| ICID | المصروفات الإدارية أكبر من الإيراد والشركات المقارنة من قطاعات مختلفة | Administrative expenses exceed revenue; the reference set is the same nine mixed-sector companies | A profitable period and same-sector peers |
| IDRE | الشركة خسرانة وإيرادها 1.9 مليون ومفيش شركة مقارنة في نفس حجمها | Lost 0.417m in 9M 2026 on 1.922m of activity revenue; no comparable company of the same size | Profit and a size-comparable set, or a method suited to a company this small |
| NHPS | 40% من الربح فروق تقييم أصول مالية والدخل نزل 57% | About 40% of pre-tax profit is a fair-value gain on financial assets; income fell 57%; the peer set is general developers, not syndicate-housing companies | A profit figure excluding the fair-value gain plus a matching peer set |
| SUGR | الربح بعد شيل فروق العملة قريب من الصفر فمكرر الربحية مش بيقول حاجة | Stripping about 161m of FX gains leaves 24.2m of nine-month profit, so the P/E built on it says nothing; on the printed profit the price is still above the band | A P/E on profit excluding FX gains, or a method that does not lean on one year's currency move |
| OCPH | النطاق متشال لحد إعادة بنائه على أساس واحد؛ أرقام المقارنة أقدم من السعر والطرف الأعلى مش محسوم | The published band was withdrawn on 7 December 2026: peer multiples dated 26 November against a 6 December close, the top edge moving between 199 and 238 on one peer's unresolved basis, and a headline claim that the price sat at the band floor when it is 8.7% above the median | A single-basis rebuild of the band, every peer multiple checked against that peer's own filing on the same date |

## Two labels added 21 December 2026

The table above is the 7 December snapshot and is left as it was. Two more codes went on a label on 21 December 2026 and are not in it:

| Code | Short label | Why there is no valuation | What would flip it |
|---|---|---|---|
| MOIN | أساس عدد الأسهم متغيّر: فيه تعديلين جوه الفترة (29/4/2025 و6/1/2026) | The share-count basis changed twice inside the period, so the figures are not on one basis | A share count that holds across the period, or the figures restated on one basis |
| NIPH | شمعة غلط جوه الفترة: شمعة 6/8/2025 طالعة 26.04 بين 40.60 و39.92 | The candle series is not sound: the 6/8/2025 candle prints 26.04 between 40.60 and 39.92 | A corrected candle series for 6/8/2025 |

Both carry the full sentence in `status_projection.json` (`label_ar`) and the short form in `status_short.json` (`short_ar`); `gen_names.mjs` carries them into `STATUS_LABELS` and `STATUS_SHORT` at build time.

## Two that are not on this list, and why

- **EALR** renders a `hold_only` card with its own close-confirmation sentence: the close needs a second source before any valuation is shown. That sentence is specific and true, and it is about the price, not the method. The peer-set limitation is real too, but replacing one specific sentence with another is a change nobody asked for. It keeps its own wording.
- **HBCO and MAAL** render study cards with a band and their own basis sentence, including HBCO's line that its band is our coverage set of 8.9 / 13.7 / 20.0 because no four listed contractors carry a usable P/E. A band built from our own coverage multiples is not a peer comparison, and that belongs in the valuation review that owns those bands, not in a label that says no valuation is shown. OCPH used to be in this group; its band was withdrawn, see below.
- Any code held with no recorded reason still prints the generic sentence. That is correct: an unexplained hold is a defect to fix, not a label to invent.

## How a band is withdrawn, and where the withholding lives

Taking a band off the page is a two-part change, and only one of the parts is in the store:

1. **`fairvalue/card_status.json`** is the source of truth for the valuation gate. Set the code's `status` to `withhold` **and** its `card_release` to `withheld`; the derivation reads either field, so changing only one leaves the code in the released set and the gate reopens on the next run.
2. **`store/index.json`** carries the derived `valuation_clear`. It is stamped by `scripts/valuation_clear_sync.py`, and the same derivation lives in `scripts/store_index.mjs` so a regenerated index reproduces it. Never hand-edit it: a hand edit looks identical today and is undone by the next sync or the next index regeneration.

**The trap, recorded as a trap:** changing only `status` to `withhold` looks like the whole change and is not. The row still reads `card_release: released`, the released set is built from either field, so the derivation keeps the code released, the next sync or index regeneration puts `valuation_clear` back, and the band returns with no edit anywhere to explain it. That is exactly what happened on 7 December until it was caught, and it is why both fields move together.

The series `status: flagged` stays exactly as the data gives it, so the price-jump banner keeps showing. Withholding a valuation and withholding a price warning are different questions with different answers, and the card now prints the recorded reason ahead of the close-confirmation wording, so the reader is told which one it is. Codes with no recorded reason keep the close wording.

That distinction exists because the flagged branch used to carry one sentence for one cause. It is now one sentence for two causes, and a branch with one sentence for two causes keeps producing sentences that are wrong about the cause.

## Before anyone builds a card: the order to check

Run these in this order. Each one is cheaper than the next, and the first that fails stops the build.

1. **Look at the live page first.** Open the code's page and read what it renders before writing a word. A code can show a notice, a `hold_only` card, a full study card, or the empty fallback, and the sentence you are about to write may be about a surface that does not exist. This is the check that would have caught six of ten labels describing the wrong page.
2. **Find which surface owns the sentence.** `displayCard` in `valuationGuard.ts` decides between the row's own `sentence_ar`, the generic `scopeReason`, and `noRowSentence`. For a `market_multiple` row that is not UTOP, the row's sentence is discarded, so editing it changes nothing.
3. **Is the gate open because of the derivation or because someone edited the store?** `fairvalue/card_status.json` decides, `store/index.json` carries the result. A withheld code must be `withhold` and `withheld` in card_status, or the next sync reopens it.
4. **Does the code have a valuation row at all?** `fairvalue/market_multiple_cards.json`. No row plus a live study means the study card renders and already carries its own explanation.
5. **Is the study there and does it agree with itself?** `studies_rest/studies_rest/pb/CODE.json`. Read `basis`, `confidence_ar` and `lines_ar`, not the card. A label that disagrees with its own study is the failure this file exists to prevent.
6. **Is the period right?** `fundamentals.json` against the study's fiscal year. June-year-end codes are listed in `JUNE_YE` in `valuationGuard.ts`; a period a year out comes from exactly this mismatch.
7. **Where does the multiple come from?** A peer panel is a comparison. Our own coverage set is not, and cannot be printed as one.
8. **What is the base?** Attributable to the parent, TTM rather than nine months times 4/3, and one-offs named. If an FX or fair-value gain is left in, the label says so.
9. **How many peers, and are they peers?** Three or more, same sector, comparable size, each with a usable P/E.
10. **Does the wording claim more than the data?** A label states a limitation. It never says the price is wrong, that the shares are cheap, or what they are worth.
11. **Tests and render.** `node build.mjs`, then `npx tsx test_v68_guard.mts`. A guard test failing means a contract moved, not that the test is stale. Then check the built output: Arabic is escaped in `dist/app.js`, and the guard sits in a lazy chunk under `dist/c/`, so grep the chunk, decode the escapes, and finally look at the deployed card.

## Where the labels live

- `status_projection.json` — per code: `label_ar`, `label_short_ar`, `basis`, `not_stated`, `source`, `state`, `verification`. The Arabic wording here is proposed and needs a native review; `verification` says so on every entry.
- `status_short.json` — the same reasons in the compact form the index rows use.
- `gen_names.mjs` — reads both files and writes `STATUS_LABELS` and `STATUS_SHORT` into `canonicalNames.ts` on every build. `canonicalNames.ts` is generated, so it is not committed with a label change; the build produces it.
- `valuationGuard.ts` — `GUARDED_CODES` decides which codes are held. `displayCard` prints `STATUS_LABELS[code]` when a code has one and the generic sentence otherwise, so a code with a recorded reason never falls back to the generic line.
