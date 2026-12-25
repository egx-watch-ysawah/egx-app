# The band queue: what was written, what is held, and what each class needs

State at the close of 25 December 2026. A card prints a band in its `range` field and again in its sentence, and the
band that is right is the one `fairvalue/ranges.json` computes from the card's own base and multiples. Where the two
disagree, `scripts/band_drift_check.py` reports the card. This file is the queue, so the next run starts from the counts
below rather than from a memory of the conversation that produced them.

## The counts, to start from

    python3 scripts/band_drift_check.py .        # 228 cards, 116 agree, 32 disagree, 80 carry no band to compare
    python3 scripts/pages_price_check.py .       # 227 pages, 126 pass, 0 fail, 81 unread, 0 disagreeing figures
    python3 scripts/band_shape_census.py .       # the 32, grouped by the shape of the sentence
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

### Named, not queued

- **CFGH**: a rounding step on one card, inside the agreeing population, unwritten and named in the report rather than
  folded into the ten.
- **GGRN**: no headline, excluded and noted.
- **CIEB**: a class of one, left alone.

## The rewriter's blast radius, measured

`band_rewrite_test.py` moves every card's band to a wrong value and runs the shipping rewriter on copies. On this tree:
**152 fields changed, 89 of them quote a percentage the substitution does not recompute, 0 fail to print the new band.**
So the rewriter is correct where it is safe and unsafe exactly where a percentage exists, and 89 is how many sentences it
would publish with a band that agrees and a figure that does not, every time a band moves. The 26 above are the ones
already stale; 89 is what the mechanism will produce again.

The next change to the writer, when it is approved, is to make it refuse a sentence that carries a percentage, so the
sentence stays visibly stale instead of becoming confidently wrong. Then those cards join the regeneration job.

## The test that was wrong, recorded so it is not repeated

The first version of `band_rewrite_test.py` compared strings and reported six writer defects that were its own blind
spot: the writer prints 36.17 as 36.2 in a sentence whose numbers carry one decimal, which is the literal's own
precision, not a lost value. It now parses the pair back out and compares numbers with half a unit of the last printed
place, the same rule the check and the rewriter use.
