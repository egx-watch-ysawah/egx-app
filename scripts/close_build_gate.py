#!/usr/bin/env python3
"""close_build_gate.py: decides whether the after-close build runs now. Prints run=true|false, session=DATE, reason=TEXT (and appends them to $GITHUB_OUTPUT).
Runs only when ALL hold: today (Cairo) is a trading day (not Friday, Saturday or a date in egx_holidays.json); the Cairo time is 16:40 or later and before 21:00;
the store has no bar for today yet (so a second run the same day does nothing); tv_close_hist.json already holds the scan rows of today (the post-15:20 scan, written by signals-gen).
Cron is UTC and Cairo changes offset, so the workflow fires at both possible UTC times and this gate keeps only the right one. Env FAKE_NOW (ISO, Cairo) is for tests.
A workflow_dispatch (a person choosing to run it) is exempt from both bounds of the window: the 16:40 EARLIEST and the 21:00 LATEST. That window stops an automatic build from firing at the wrong hour, not a person from running one deliberately. The trading day, the store and the scan conditions still apply, and the final-close rule still decides whether the data may publish. When a bound is skipped the reason says so, and by which trigger.
Usage: python3 scripts/close_build_gate.py [--root .]"""
import argparse, datetime, json, os, sys
from zoneinfo import ZoneInfo
CAIRO = ZoneInfo('Africa/Cairo'); EARLIEST = datetime.time(16, 40); LATEST = datetime.time(21, 0); MIN_SCAN_ROWS = 20
def decide(root, now, trigger=''):
    d = now.date()
    try: hol = set(json.load(open(os.path.join(root, 'egx_holidays.json')))['dates'])
    except Exception: hol = set()
    if d.weekday() in (4, 5) or d.isoformat() in hol: return False, d.isoformat(), 'not a trading day'
    manual = trigger == 'workflow_dispatch'
    if not manual and now.time() < EARLIEST: return False, d.isoformat(), 'before 16:40 Cairo'
    if not manual and now.time() >= LATEST: return False, d.isoformat(), 'after 21:00 Cairo (too late for the same-day build)'
    man = json.load(open(os.path.join(root, 'store/manifest.json')))
    top = max((r.get('as_of') or '' for r in man['rows'] if r.get('status') != 'none'), default='')
    if top >= d.isoformat(): return False, d.isoformat(), 'store already has %s' % top
    try: rows = json.load(open(os.path.join(root, 'tv_close_hist.json')))['days'].get(d.isoformat(), {}).get('rows', {})
    except Exception: rows = {}
    if len(rows) < MIN_SCAN_ROWS: return False, d.isoformat(), 'the post-close scan for %s is not in tv_close_hist.json yet (%d rows)' % (d.isoformat(), len(rows))
    skipped = [w for w, hit in (('16:40 earliest', now.time() < EARLIEST), ('21:00 cutoff', now.time() >= LATEST)) if manual and hit]
    return True, d.isoformat(), ('ok (trigger=workflow_dispatch, a person ran it deliberately: %s skipped; the window guards the scheduled build)' % ' and '.join(skipped) if skipped else 'ok')
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default='.'); a = ap.parse_args()
    now = datetime.datetime.fromisoformat(os.environ['FAKE_NOW']).replace(tzinfo=CAIRO) if os.environ.get('FAKE_NOW') else datetime.datetime.now(CAIRO)
    run, session, reason = decide(os.path.abspath(a.root), now, os.environ.get('GITHUB_EVENT_NAME', ''))
    out = 'run=%s\nsession=%s\nreason=%s' % (str(run).lower(), session, reason); print(out)
    if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'], 'a').write(out + '\n')
if __name__ == '__main__': main()
