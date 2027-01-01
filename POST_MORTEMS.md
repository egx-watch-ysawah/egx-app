# Post-mortems

THIS IS NOT THE REGISTER OF OPEN DEFECTS. docs/KNOWN_DEFECTS.md is the register - an entry lives there while it is
open and leaves it when it is fixed. This file is the record of shapes of fault this repo has hit and what now stops them,
which is history rather than a list of things to do.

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

## A source history that ENDS and a source history with a HOLE look identical in a continuity record

**Seen:** 31 December 2026, reading the eight codes `store/manifest.json` lists as not reaching the 2026-12-30 session. Every one carried `blocked: no_fetch_row_for_<date>`, which reads as "the source published nothing that day" and is a statement about one fetch, not about the exchange. Checked against a second published history (startamarkets.com/symbol/<CODE>/history) the eight split three ways, and only one of the three is a fault:

- **The source ENDS where the store ends.** ELNA: the store's last bar is 2026-12-10 and the second history's last row is also 2026-12-10 (close 39.22, volume 7), with the same open, high and low printed on every session for weeks and volumes of 1, 7, 45 and 514. A name that barely trades produces no bar and the series stops. The store row is honest; the wrong part is `status: "normal"` on a stock that has stopped moving.
- **The source has a HOLE the store never took.** MPRC: the store's last bar is 2026-12-10 at 38.05 while the second history publishes 2026-12-13, 14, 15 and 16 (32.24, 30.49, 29.96, 28.56 - about 25% down). Four sessions existed and were never captured, and the record said there was nothing to fetch.
- **The source is BEHIND the store.** AIH, CFGH and EGSA: their second histories end 2026-12-16, 2026-12-06 and 2026-12-06, all earlier than the store's own last bar (2026-12-27, 2026-12-24, 2026-12-21), so a second history cannot evidence a hole there at all. ELEC is the same case by one session (store 2026-12-29, second history 2026-12-28).

**The rule:** a row that has stopped is not a fact until it is asked which of the three it is. `blocked: no_fetch_row_for_<date>` supports the first two and never the third, and it must not be read as the exchange having published nothing. TradingView stays the app's source; a second published history is where a hole is found, and a source that stopped feeding the app has not stopped being evidence of what happened.

**Still open:** `blocked` has no field that separates "the fetch asked and got nothing" from "a second history has rows we never took", so this distinction lives in this file and not in the record. MPRC (2026-12-13 to 16) and ELSH (2026-12-20, 21, 22, 23, 24, 27) are the backfill list; the other six are not.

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

## A capture that lands on the day's open is the pre-settlement shape, not a second one

**Seen:** 25 December 2026, re-measuring `live_prices.json` against the store. RAKT's live row reads 22.35 against a
previous close of 21.25, and the store's 24 December bar opens 22.35, highs 22.35, lows 21.25, closes 21.25 - which
reads as the day's opening print being taken for its price. **It is not.** The row carries its own stamp, `ut`
1798112165, which is 14:43 Cairo on 24 December, so it is the pre-settlement capture: the price at 14:43 happened to
still be the open because the name had not moved yet, and the close came later. Its volume, 3224, equals the settled
bar's volume, so the row is a snapshot of a day in progress and not an opening print taken after settlement.

**Now:** nothing to fix for this shape. The capture already carries `volume` on every row, and a zero-volume row is held
back as `no_volume_today` before it is written, so a capture cannot record a zero-volume open. A name that trades only at
its open and never again has its open as its close, which is a correct reading rather than a fault.

**Still open:** nothing, and the entry is kept rather than deleted because the reading is the trap: a live price equal
to the day's open looks like a distinct failure and is the pre-settlement capture in a thin name's clothing. Read the
row's own stamp before naming a new shape.
