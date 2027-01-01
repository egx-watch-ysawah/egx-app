# The range scorecard as a fixed panel

Decision taken by main, 1 January 2027. Written down before the build, because the one question it turns on - what a
republished band does to a measurement in flight - changes the meaning of every number the card prints.

## The decision

The scorecard scores a **fixed panel**: the current published band for every code in the store, re-measured at each
session's close. Not every range ever published. The population is the 226 codes, the same population every session, so
the denominator does not move, the file does not grow with the calendar, and the question the card answers is the one a
reader is actually asking: do the bands we are publishing right now hold.

## The one line that had to be settled first

**A band that is replaced mid-window is not restarted and not discarded: the band that was live when the window opened is
measured over the 20 sessions that follow its own publication and counts as one measurement, and the replacement opens
its own row from the session it was published - so `tracked` stays one row per code, while the rate counts every band
that was actually published.**

Why this answer and not the other two:

- **Restarting the row on republication** would make the panel measure only the bands nobody had to change, which are
  exactly the bands that were right. It silently deletes the outcome of a band that was wrong, and a scorecard that
  deletes its misses is worse than no scorecard.
- **Discarding the old row and keeping only the replacement** is the same deletion with a different name.
- **Carrying both** costs a bounded number of extra rows (how many bands change in a 20-session window is small: the
  pilot had five supersessions across 230 codes in one day) and keeps the measurement honest in both directions: the
  replaced band's window finishes and counts, and the replacement is measured from its own first session. A code can
  therefore contribute two measurements to one window, which is correct - two different bands were published and both
  were claims.

`tracked` is still one row per code (the panel), so the card's denominator stays 226. The rate's `n` counts
measurements, and the two are labelled separately on the card.

## Mechanics

- **Entry.** One row per **band**, not per session, written by `scripts/range_score_resolve.py` in an append phase that
  runs before its resolve phase, from `fairvalue/ranges.json` (the same file the cards are published from, which already
  carries `range.low/base/high`, `width_pct`, `price`, `price_date`, `marker` and `gap_pct` - the exact fields a ledger
  row carries, so nothing is recomputed at seed time).

  **A band that has not changed is not re-seeded.** The row opened when it was first published is still measuring it; a
  new row every session would measure the same band twenty times over overlapping windows, and a rate built on twenty
  copies of one observation is not a rate. So the append phase adds a row only when the band differs from every open row
  for that code, or when the code has no open row. That is also the answer to "226 ranges a session": it is not 226 - it
  is the number of bands that actually changed, which the pilot's own history puts at a handful a day, plus one row per
  code when a resolved band is still the band being published.
- **Id.** `CODE@published_at-vN`, the shape the file already uses. A code that already has an open row and is
  republished with a different band gets `v(N+1)`; the old row is marked `superseded` with `superseded_at` and a reason,
  which is the state the file already models and `ui2026/RangeCard.tsx` already renders.
- **Skipped rows.** A code with no band (`computed: false` / `range: null`), a row whose `price_date` is not the session
  being published (a card still priced on an older close would be measured from the wrong anchor), and a row marked
  `price_provisional` are not seeded; the run names how many it skipped and why - the same discipline as the resolve
  phase's `no_range` state.
- **Resolution.** Unchanged: the 20th and 60th session after `price_date`, from the store's own calendar, never
  recomputed once filled.

## Retirement, and why it cannot land on its own

Resolved rows leave the served file and their outcomes fold into counters. That is the half that removes the growth:

| horizon kept | open rows at steady state | served size |
| --- | --- | --- |
| 20 sessions only | 226 x 20 = 4,520 | ~6 MB |
| 20 and 60 | 226 x 60 = 13,560 | ~18 MB |

Either way it is too much to fetch on every home-page open, so the served file should carry the counters and the open
rows, and the card should read its rates from the counters rather than by filtering rows. **That is the coupling:** today
`ui2026/RangeCard.tsx` computes `res`, `outR`, `inR` and both rates by filtering `entries`, so a file with no resolved
rows makes it print «0 من 226». Retirement and the card's switch to counters must therefore land in one commit, together
with the counters below - not one before the other.

```json
"counters": {
  "tracked": 226,                  // codes in the panel
  "resolved20": 0, "resolved60": 0,
  "min_sample": 30,                // unchanged
  "groups": {
    "above":  {"n": 0, "hits": 0, "vs_egx30_sum": 0.0, "gap_narrowed": 0},
    "below":  {"n": 0, "hits": 0, "vs_egx30_sum": 0.0, "gap_narrowed": 0},
    "inside": {"n": 0, "hits": 0}
  },
  "excluded": {"band_changed": 0}
}
```

`hits` for `above`/`below` is `direction_correct`; for `inside` it is `in_band`. `vs_egx30_sum` and `gap_narrowed` are
carried so the means survive the rows. A row retired into these counters must be counted exactly once, which is why the
retirement step writes the counters and removes the row in the same file write - a crash between the two is the one way
to lose a measurement.

## The 230 pilot rows

They stay where they are, labelled as the pilot: every published range as of 29 November 2026, measured once. That is a
different measurement from a rolling panel - it is one window, not a panel re-measured each session - and folding it into
the panel's counters would mix a single window into a rate that claims to be about the bands we publish now. The panel's
counters start at zero on the day the append phase first runs, and the card can keep the pilot's counts as their own
labelled block if it is worth keeping at all.

## Not built in this run

Nothing above is in the tree. The reason is the coupling in "Retirement": the change is one atomic piece - append,
retire, counters, and the card reading them - and the card cannot be rendered in this environment (no `react` in the
tree), so a blind rewrite of the block that prints the app's public accuracy is exactly the kind of change this whole
task exists to stop. The next run should build it in one commit, with the card's text checked against a fixture that has
resolved rows in counters and none in `entries`.
