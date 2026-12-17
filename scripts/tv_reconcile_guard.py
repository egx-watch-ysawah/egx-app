#!/usr/bin/env python3
"""tv_reconcile_guard.py: may this stored scan date be reconciled against the store? Standard library only.

The record in tv_close_rows.json exists to show that a session's stored TradingView scan agrees with Starta's
official bar for that session. On 16 December 2026 it did something else. The build wrote a 16 December bar into
the store from the same TradingView feed, that made the date fall inside the reconcile set, the 15:26:55 scan was
compared with the bar the build had just written, the bar was named starta_close, 51 differences of 221 were
recorded, and then the scan the differences were measured against was deleted. That date never had a Starta bar
and never had a chained row, so the record claimed a reconciliation of a session that was never chained, against
a source it shared with itself.

decide() is the question the loop should have asked before writing anything. Both conditions are required:
  1. a Starta bar for the date: the date is at or before Starta's last official bar, or the store's own segment
     record says Starta supplied the bar for the date;
  2. a chained row for the date: the chain covered the date in the previous run.
Either condition alone lets 16 December through. The first fails today because Starta's last bar is 26 November.
The second passes today because 16 December was chained before the store held a bar for it.

Read-only: this decides, it does not write.
"""


def decide(date, starta_last, starta_row, chained):
    """(ok, reason). reason is the phrase the run prints when it refuses, and 'ok' when it accepts."""
    d = str(date or '')
    if not d:
        return False, 'no session date'
    if not starta_row and not (starta_last and d <= str(starta_last)):
        return False, "no Starta bar for the session (Starta's last official bar is %s)" % (starta_last or 'unknown')
    if not chained:
        return False, 'no chained row for the session'
    return True, 'ok'


def refusal_line(date, reason, rows):
    """The one line the run prints when it refuses a date: which date, why, and what it kept instead of dropping."""
    return 'reconcile refused %s: %s; the %d stored scan row(s) are kept' % (date, reason, int(rows or 0))
