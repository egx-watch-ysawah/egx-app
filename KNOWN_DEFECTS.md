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
