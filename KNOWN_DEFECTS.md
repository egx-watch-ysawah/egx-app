# Known defects

Shapes of fault this repo has hit, written down so the next person sees the gap and not only
its repair. One entry per defect: what it looked like, what was missing, what now stops it.

## The store could append a session and leave the one before it out

**Seen:** 16 December 2026. The 16:40 build would have appended 16 December onto a store whose
last bar was 14 December. 15 December would never have entered the store while its 222 bars
sat in `tv_close_hist.json` unused. Nothing would have caught it; it would have surfaced weeks
later as a chart with a hole and no way to date the hole.

**The four guards that existed** in `scripts/store_extend_session.py`, and what each asks:

1. `ok(bar)` — is the bar itself valid (numbers, `0 < low <= min(open, close) <= max(open, close) <= high`, volume > 0).
2. `MAXMOVE` 12% — does the new close move more than 12% against the previous close.
3. `OVL` 0.5% — do the stored bars the fetch overlaps disagree with it by more than half a percent.
4. `already has DATE` — does the file already hold the date being appended.

Every one of them looks at the bar being added or at the file it is added to. **None asks
whether the session immediately before it is present**, which is the one question that decides
whether the append leaves a hole behind it.

**Now:** `prev_session()` and `store_as_of_max()` in the same file. The run stops before
writing anything when the store's newest bar is not the session immediately before the one
being appended, and the failure names both dates:

```
REFUSED: the store ends at 2026-12-16 and this run appends 2026-12-18, whose previous session is 2026-12-17. Appending would leave 2026-12-17 out of the store. Nothing was written.
```

**Still open:** the guard is global — it asks whether the store as a whole ends on the right
session. Per-code holes exist that it cannot see (measured 17 December: CRST, TWSA, CPCI and
CFGH each miss a session the rest of the store holds, and ADRI's 9–14 December hole is the
documented restatement case). A per-code check is the next step, not part of this one.

## A store row could stop, or skip, and look normal on the page

**Seen:** 17 December 2026. The market-level guard above passes with rows behind it, because it
reads the store's newest bar as one series. Seven codes are not in the market's shape while the
store as a whole ends on 16 December: ELNA and MPRC both end on 10 December (four sessions
behind), TWSA on 14 December, CPCI on 15 December, and CRST, CFGH and ADRI reach 16 December but
each skip a session inside that span. A chart that stops on 10 December, or a candle series with
a day missing, says nothing about why.

**What existed:** `scripts/store_staleness_check.py` already named every row more than one session
behind, with the extend run's own reason, into an issue. It ran; it did not reach a reader, and it
never stopped an append. A detector that reports to nobody is the shape of fault this file exists
for.

**The two gaps it left:**

1. `store_extend_session.py` appended any code whose last bar was older than the session being
   added, so a code at 14 December would take 17 December and skip 15 and 16 for good.
2. The reason a row stopped lived in `store/session_extend_report.json`, which covers one run and
   is overwritten the next.

**Now:** the continuity question is asked per code. A code whose last bar is not the session
immediately before the one being appended is refused with
`store ends 2026-12-14, not 2026-12-16, so appending 2026-12-17 would skip 2026-12-16`, and one
stale code does not block the other 220. The per-code record is written into
`store/manifest.json` under `continuity`: for every code that does not reach the session, its
`as_of`, the `missing` sessions, a stable `kind` (`store_behind`, `no_source_row`,
`move_not_reconciled`, `fetch_disagrees`, `invalid_bar`) and the run's own words. It sits in the
manifest rather than as `store/continuity.json` because four scripts glob that directory as stock
files and only two of them skip a name they do not recognise.

**Still open:** the page does not yet read it. Until it does, the record is on the store and not
in front of a reader, which is where this entry started.

## A guard that blocks the repair it made necessary gets bypassed by hand

**Seen:** 17 December 2026, an hour after the per-code guard above landed. The market-level guard
refused a run for 15 December because the store as a whole ends on 16 December, which is exactly
the run a code stuck at 14 December needs. Left alone, the first repair would have been made with
the guard switched off by hand, and after that it is not a guard.

**Now:** `store_extend_session.py DATE --fetch FILE --backfill --codes TWSA` appends the named
codes only, skips the market-level adjacency check because a repair is by definition a run against
a store that has moved past DATE, and keeps the per-code check: a named code whose last bar is not
the session before DATE is refused, so a repair is one step and cannot silently repair a chain. It
writes `store/backfill_report.json` rather than overwriting the day's `session_extend_report.json`,
and the report says it was a backfill run.

**Still open:** the page does not read any of it yet.

## The capture can take the day's opening print as the price on a thin name

**Seen:** 25 December 2026, re-measuring `live_prices.json` against the store. RAKT's live row is 22.35 with a previous
close of 21.25, and the store's bar for 24 December opens 22.35, highs 22.35, lows 21.25, closes 21.25. So the capture
recorded the day's OPENING print as the session's price, on a stock under liquidation since February 2024 that barely
trades. This is not the pre-settlement shape and not a stale close: it is a different number from the same day, taken at
the wrong end of a range nothing traded through, and the row is indistinguishable from a settled close by its date.

**Now:** the page labels a capture taken before 15:30 Cairo as pre-settlement by the capture's own stamp rather than by
the `settled` field, because the field only exists on files written from 25 December and the files already in the tree
carry no field at all (`PriceStale.tsx`). That covers RAKT's 14:43 row, because the clock happens to be wrong there too.

**Still open:** nothing distinguishes an opening print from a close when the capture is after settlement. A name that
never trades after its open returns a row equal to that open on any capture, and no field on the row says so. The clock
cannot answer this one; it needs the bar's own volume or trade count beside the price.
