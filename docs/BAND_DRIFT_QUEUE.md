# The band queue: what was written, what is held, and what each class needs

State at the close of 25 December 2026. A card prints a band in its `range` field and again in its sentence, and the
band that is right is the one `fairvalue/ranges.json` computes from the card's own base and multiples. Where the two
disagree, `scripts/band_drift_check.py` reports the card. This file is the queue, so the next run starts from the counts
below rather than from a memory of the conversation that produced them.

## The counts, to start from

    python3 scripts/band_drift_check.py .        # 228 cards, 116 agree, 32 disagree, 80 carry no band to compare
    python3 scripts/pages_price_check.py .       # 227 pages, 126 pass, 0 fail, 81 unread, 0 disagreeing figures
    python3 scripts/band_shape_census.py .       # the 32 grouped by shape, plus the 4 whose field is right and whose
                                                 # sentence is not
    python3 scripts/band_rewrite_test.py .       # what the rewriter does to a band it is asked to move

`band_drift_check` exits 2 while anything drifts and does not block the build; its flip condition is written beside its
exit. The tolerance is half a piastre (0.005) on every endpoint, because a band endpoint is money to two decimals.

## Written: ten cards, 25 December

Ten cards whose band sentence carries no derived figure. Their band rested on a base that has since moved, so the field
and the sentence moved together to the `ranges.json` band, the sentence's own words untouched, its printed precision
kept. Nothing else on those cards changed.

| card | before (low/base/high) | after |
| --- | --- | --- |
| AFDI | 18.83 / 56.67 / 73.96 | 18.63 / 56.67 / 73.77 |
| ASPI | 0.26 / 0.33 / 0.45 | 0.26 / 0.32 / 0.45 |
| BINV | 20.15 / 35.05 / 49.95 | 20.15 / 35.34 / 50.24 |
| CANA | 22.77 / 29.85 / 39.22 | 22.77 / 29.85 / 39.72 |
| CEFM | 90.04 / 103.25 / 137.30 | 90.52 / 104.25 / 138.68 |
| OCDI | 20.78 / 23.24 / 24.90 | 20.75 / 22.51 / 24.60 |
| SCEM | 37.21 / 117.05 / 125.57 | 36.91 / 118.13 / 125.26 |
| SEIG | 82.68 / 218.25 / 344.20 | 83.53 / 220.65 / 342.39 |
| TMGH | 76.28 / 85.55 / 91.40 | 74.94 / 80.43 / 87.62 |
| UEFM | 322.02 / 364.88 / 484.45 | 323.72 / 364.88 / 484.05 |

Commit `0c954ed3`. After it: 116 agree, 32 disagree.

## Held: the 32, in three classes that are not interchangeable

`band_shape_census.py` decides the class from the sentence, and the classes are different jobs. Do not run them as one.

### 1. PAIR+PCT, 26 cards: the sentence prints the band and a percentage off it

Regeneration, not substitution. Move the band and the percentage is wrong; a round trip restores both, which is why the
round-trip test passed and proved nothing. The 26 group into four shapes, biggest first:

- **8** `السعر N (N ديسمبر N) فوق النطاق التقريبي (N إلى N) بحوالي N%.` ALUM ARAB AREH EOSB GIHD ICID MILS MMAT
- **4** `السعر N (N ديسمبر N) تحت النطاق التقريبي (N إلى N) بحوالي N%.` ADCI AXPH EDFM SMFR
- **4** `السهم عند N (N ديسمبر N) فوق النطاق المحسوب (N لـ N) بحوالي N%.` AMIA ATQA CCRS SIPC
- **2** `السعر N (N ديسمبر N) دولار أقل من النطاق التقريبي (N إلى N) بحوالي N%.` EGBE FAITA
- **8 singles**, one shape each: ABUK MASR MEPA NINH PHAR RREI TAQA UBEE

Work the biggest bucket first: if only part of the job lands, the part that lands is the part most readers see.

### 2. THIRD, 3 cards: the sentence's band matches neither the field nor ranges.json

ACTF, ADPC, ORHD. Two numbers are wrong, not one, and which source the sentence was written from is unknown. ADPC is
the proof that a field-only write is not enough: its field would move to 2.05/2.51/4.70 while its headline still printed
1.88 to 4.64. Read each card before writing it. These overlap the third-place list (HALN NARE SKPC TANM), so the two
lists are one job, not two.

### 3. SINGLE, 3 cards: one endpoint and a percentage, no pair

ADRI, HRHO, MPCO. There is no pair to substitute, and the percentage is derived, so they belong to the regeneration job
as a shape of their own. ADRI is the one card here whose headline carries no band at all: it is a stale-data notice with
a 0.5% caveat, so its repair is the data, not the sentence.

### 4. STALE-SENTENCE, 4 cards: the field is right and the sentence is not

HALN NARE SKPC TANM. These are the tail of the third-place class: the field agrees with ranges.json, the headline prints
a band it does not carry. Nothing reports them but `band_shape_census.py`, because `band_drift_check` reads the field.

### Named, not queued

- **CFGH**: a rounding step on one card, inside the agreeing population, unwritten and named in the report rather than
  folded into the ten.
- **GGRN**: no headline, excluded and noted.
- **CIEB**: a class of one, left alone.

## The standing guard: the writer refuses a sentence that prints a percentage

`band_rewrite_test.py` moves every card's band to a wrong value and runs the shipping rewriter on copies. Before the
guard landed it measured: **152 fields changed, 89 of them quoting a percentage the substitution does not recompute, 0
failing to print the new band.** The rewriter was correct where it was safe and unsafe exactly where a percentage
exists.

That number is the reason for the rule that now sits in `band_text_sync.py`: **a band move produces up to 89 sentences
that would be confidently wrong if the writer rewrote them**, so the writer does not rewrite them. It refuses, and the
refusal names the card and the figures:

    REFUSED ABUK: headline_ar prints a percentage (29.5%) - its band is left as it was; the card goes to the
    sentence-regeneration list, not to this rewriter

On a simulated move of every band: 65 cards still get their safe sentences rewritten, 92 cards have a sentence refused
(102 field-level refusals). A sentence left alone is a defect a reader can see; a sentence rewritten to agree with itself
while its percentage does not is a defect nobody can see. Refusing is the honest failure.

After the guard, `band_rewrite_test.py` reads 63 fields changed, 0 quoting a percentage, 0 failed - the assertion is now
satisfied by the guard rather than by the cards being right.

**The population this creates, and where it is listed.** A refused sentence keeps the band it had, and
`band_drift_check` reads the field only, so it calls that card clean. `band_shape_census.py` therefore reports a second
population beside the drift: cards whose field is right and whose sentence prints a band the field does not carry. Today
that is four: **HALN NARE SKPC TANM**. It will grow as band moves are refused, and it is the list the regeneration job
works from.

## The test that was wrong, recorded so it is not repeated

The first version of `band_rewrite_test.py` compared strings and reported six writer defects that were its own blind
spot: the writer prints 36.17 as 36.2 in a sentence whose numbers carry one decimal, which is the literal's own
precision, not a lost value. It now parses the pair back out and compares numbers with half a unit of the last printed
place, the same rule the check and the rewriter use.

## The order to work in (main, 25 December 2026)

1. The writer's refusal. **Landed.**
2. The two shapes that cover 18 of the 26: `فوق النطاق التقريبي` (ALUM ARAB AREH EOSB GIHD ICID MILS MMAT) and
   `تحت النطاق التقريبي` (ADCI AXPH EDFM SMFR). Biggest group first, so a partial landing is the part most readers see.
3. The singles: ABUK MASR MEPA NINH PHAR RREI TAQA UBEE, plus the `السهم عند ... فوق النطاق المحسوب` shape (AMIA ATQA
   CCRS SIPC) and `دولار أقل` (EGBE FAITA).
4. Last, one card at a time: the three third-place cards (ACTF ADPC ORHD) and ADRI. Two numbers being wrong is not a
   batch problem, and ADRI's repair is the stale data behind the notice, not the sentence.

## A matcher finds its shape in things that are not sentences

The refusal's first version looked for `N%` in every string on the card and refused a percent-encoded URL, printing
eighty "percentages" it had read out of one address. A rule that matches a shape will match that shape wherever it
appears, including in data that is not prose, so the first version of any such rule is tested against the real tree
rather than against a sample - the sample is the one place the URL is not. The refusal now skips locator fields, and it
fires only on a sentence it was about to change, which is the narrower and truer condition: the danger is a band moved
under a percentage, not a percentage existing.
