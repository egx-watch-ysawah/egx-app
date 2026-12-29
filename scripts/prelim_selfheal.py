#!/usr/bin/env python3
"""prelim_selfheal.py: if the preliminary bar is not today's, rebuild it - and let the builder answer whether it should exist.

WHY THIS EXISTS (main, 28 December 2026). The whole close came within one cron of not happening on 27 December: prelim-bar
is scheduled at 12:30, 13:30 and 14:30 UTC and one run fired, 48 minutes late, at 15:18 Cairo - two minutes before the 15:20
floor, so it built nothing. The other two crons produced no run. prelim_bars.json stayed at 2026-12-24, signals_gen refused
the session on three separate runs, and the 16:40 close-build would have declined. A hand dispatch at 14:19Z unblocked it.

The distinction that makes a self-heal safe already exists inside the builder: scripts/prelim_bar.py refuses a non-trading
day and refuses before 15:20 Cairo ("too early or not a trading day, no build"). So this script does not re-decide either
question - a second definition of "trading day" would be the two-writer fault in a new place. It asks only whether the bar
is today's, and when it is not and the session has closed, it runs the builder and reports what the builder said.

Usage:
  python3 scripts/prelim_selfheal.py --check   # report only; exit 0 always
  python3 scripts/prelim_selfheal.py --heal    # run the builder when the bar is not today's; exit 1 only if it stays stale
"""
import json, os, subprocess, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')
FLOOR = '15:20'   # the builder's own floor; repeated here only to avoid waking it for nothing

def bar(root='.'):
    try:
        return json.load(open(os.path.join(root, 'prelim_bars.json'), encoding='utf8')) or {}
    except Exception:
        return {}

def main():
    heal = '--heal' in sys.argv
    now = datetime.now(timezone.utc).astimezone(CAIRO)
    today = now.strftime('%Y-%m-%d')
    b = bar()
    have = str(b.get('date') or '')[:10]
    print('prelim self-check: bar=%s today=%s cairo=%s' % (have or 'none', today, now.strftime('%Y-%m-%d %H:%M')))
    if have == today:
        print('prelim self-check: the bar is today\'s, nothing to heal')
        return 0
    if now.strftime('%H:%M') < FLOOR:
        print('prelim self-check: before %s Cairo, the session has not finished - nothing to heal' % FLOOR)
        return 0
    if not heal:
        print('prelim self-check: STALE and the session has closed - --heal would run scripts/prelim_bar.py')
        return 0
    print('prelim self-check: STALE - running the builder, which refuses a non-trading day and an early run itself')
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), 'prelim_bar.py')],
                       capture_output=True, text=True)
    out = ((r.stdout or '') + (r.stderr or ''))[-3000:]
    print(out)
    # THE DISCRIMINATOR IS THE BUILDER'S REFUSAL REASON, NOT ITS EXIT CODE (main, 29 December 2026). A non-trading day
    # is not a fault and must not fail a build: the builder says so itself and exits 0, and the bar is then correctly
    # yesterday's. Any other reason the bar is still not today's is a failure and names the day it expected.
    if 'too early or not a trading day' in out:
        print('prelim self-check: the builder refused the session itself - not a trading day (or before the floor), so there is no bar to heal and nothing is wrong. Not a failure.')
        return 0
    if r.returncode != 0:
        print('prelim self-check: the builder exited %d; its own output is above and it has refused, not failed' % r.returncode)
    b2 = bar()
    have2 = str(b2.get('date') or '')[:10]
    print('prelim self-check: after the heal bar=%s built_at=%s' % (have2 or 'none', b2.get('built_at_cairo')))
    if have2 == today:
        return 0
    print('prelim self-check: STILL not today\'s bar after the heal - the builder refused or the scan has no bar yet')
    return 1

if __name__ == '__main__':
    sys.exit(main())
