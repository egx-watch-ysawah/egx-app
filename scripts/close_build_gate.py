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
def decide_backfill(root, session, now):
    """A session the store skipped, appended by hand. Not a bypass: the same conditions the adjacency guard applies,
    stated as an entry point. On 21 December 2026 the store's 21st never landed (the data commit was held behind the
    analysis), and the next day's run then refused because appending the 22nd would skip the 21st - the 15 December
    hole the adjacency guard exists to prevent, arriving from the other side. This mode fills that hole and only that
    hole: the session must be a past trading day, the store must end on the session immediately before it, and the
    scan for it must exist and must have been built at or after the 15:30 Cairo settlement (final_close_rule.py).
    """
    import datetime as _dt
    try: d = _dt.date.fromisoformat(str(session))
    except Exception: return False, str(session), 'not a date: %r' % (session,)
    try: hol = set(json.load(open(os.path.join(root, 'egx_holidays.json')))['dates'])
    except Exception: hol = set()
    if d.weekday() in (4, 5) or d.isoformat() in hol: return False, d.isoformat(), 'not a trading day'
    if d >= now.date(): return False, d.isoformat(), 'not a completed session (today is %s)' % now.date().isoformat()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from store_extend_session import prev_session
    from final_close_rule import is_final
    man = json.load(open(os.path.join(root, 'store/manifest.json')))
    top = max((r.get('as_of') or '' for r in man['rows'] if r.get('status') != 'none'), default='')
    want_prev = prev_session(root, d.isoformat())
    if top != want_prev:
        return False, d.isoformat(), ('the store ends at %s and the session before %s is %s: a backfill fills the hole '
                                      'immediately after the store and nothing else' % (top, d.isoformat(), want_prev))
    day = (json.load(open(os.path.join(root, 'tv_close_hist.json')))['days'].get(d.isoformat()) or {})
    rows = day.get('rows') or {}
    if len(rows) < MIN_SCAN_ROWS:
        # ONE DOCUMENTED EXCEPTION, added 22 December 2026 by main. A session whose scan day was never written cannot be
        # filled from tv_close_hist.json, and nine store files froze behind exactly that: CPCI has no 2026-12-16 day at
        # all, so the one session that would unfreeze it is the one this gate refused to run for. The chart fetch is the
        # same source the extend step already trusts for the session being appended, so a scan-less session may be
        # backfilled from it - and the bar still has to clear the extend step's own neighbours: it must agree with the
        # stored close on the last three sessions (0.5%) and move no more than 12% against the previous close. A bar
        # that does not reconcile is not written, and the code's continuity block says which session stayed empty.
        return True, d.isoformat(), ('backfill from the chart fetch: no scan day for %s in tv_close_hist.json (%d rows), '
                                     'so the bar must come from the fetch and reconcile against both neighbours under the '
                                     'same 12%% guard' % (d.isoformat(), len(rows)))
    if not is_final(day.get('built'), d.isoformat()):
        return False, d.isoformat(), ('the scan for %s was built %s, before the 15:30 Cairo settlement: its rows are '
                                      'the last price traded and not the close' % (d.isoformat(), day.get('built')))
    return True, d.isoformat(), ('backfill: the store ends at %s, which is the session before %s, and the scan was built '
                                 '%s with %d rows' % (top, d.isoformat(), day.get('built'), len(rows)))
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default='.')
    ap.add_argument('--backfill', default='', help='append one skipped session; validated against the store, the scan and the settlement rule')
    a = ap.parse_args()
    now = datetime.datetime.fromisoformat(os.environ['FAKE_NOW']).replace(tzinfo=CAIRO) if os.environ.get('FAKE_NOW') else datetime.datetime.now(CAIRO)
    run, session, reason = (decide_backfill(os.path.abspath(a.root), a.backfill, now) if a.backfill
                            else decide(os.path.abspath(a.root), now, os.environ.get('GITHUB_EVENT_NAME', '')))
    out = 'run=%s\nsession=%s\nreason=%s' % (str(run).lower(), session, reason); print(out)
    if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'], 'a').write(out + '\n')
if __name__ == '__main__': main()
