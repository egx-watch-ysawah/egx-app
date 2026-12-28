#!/usr/bin/env python3
"""session_guard.py: a price pass may not run while the session is open.

The standing rule: a print taken before the 15:30 Cairo settlement is the last trade the feed saw, not that day's
close, and writing it as a close is the one thing a price pass must never do. price_sync.py has no session guard of
its own, and on 28 December 2026 it was dispatched twice inside the session - 09:30 and 10:31 Cairo - against that
rule. Nothing reached the tree that day, and that is luck, not a guard.

This is the guard, on the clock rather than on a flag: a run between 10:00 and 15:30 Cairo on a trading day exits 1
with the reason printed, so a dispatch inside the session stops before it writes anything.

Usage: python3 scripts/session_guard.py [root]
Exit 0 when the pass may run, 1 inside the session. Stdlib only.
"""
import datetime
import json
import os
import sys
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')
OPEN = datetime.time(10, 0)      # the continuous session opens
SETTLED = datetime.time(15, 30)  # final_close_rule: a TradingView close is final at or after this


def trading_day(root, day):
    """Sunday to Thursday and not a date in egx_holidays.json. Same rule the rest of the tree uses."""
    if day.weekday() in (4, 5):   # Friday, Saturday
        return False
    try:
        with open(os.path.join(root, 'egx_holidays.json'), encoding='utf-8') as fh:
            hol = set(json.load(fh).get('dates') or [])
    except Exception:
        hol = set()
    return day.isoformat() not in hol


def main(argv):
    root = argv[1] if len(argv) > 1 and not argv[1].startswith('--') else '.'
    now = datetime.datetime.now(CAIRO)
    if trading_day(root, now.date()) and OPEN <= now.time() < SETTLED:
        print('REFUSED: %s Cairo on %s is inside the session (open 10:00, settled 15:30). A price taken now is a '
              'print, not a close, and this pass may not write it as one. Run it after the settlement.'
              % (now.strftime('%H:%M'), now.date().isoformat()))
        return 1
    print('session guard: %s Cairo on %s is outside the session, the pass may run'
          % (now.strftime('%H:%M'), now.date().isoformat()))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
