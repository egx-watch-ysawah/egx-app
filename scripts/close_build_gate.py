#!/usr/bin/env python3
"""close_build_gate.py: decides whether the after-close build runs now. Prints run=true|false, session=DATE, reason=TEXT (and appends them to $GITHUB_OUTPUT).
Runs only when ALL hold: today (Cairo) is a trading day (not Friday, Saturday or a date in egx_holidays.json); the Cairo time is 16:40 or later and before 21:00;
the store has no bar for today yet, or it has today and the analysis does not (so a second run the same day
does nothing, while a run that is only the missing analysis is allowed); tv_close_hist.json already holds the scan rows of today (the post-15:20 scan, written by signals-gen).
Cron is UTC and Cairo changes offset, so the workflow fires at both possible UTC times and this gate keeps only the right one. Env FAKE_NOW (ISO, Cairo) is for tests.
A workflow_dispatch (a person choosing to run it) is exempt from both bounds of the window: the 16:40 EARLIEST and the 21:00 LATEST. That window stops an automatic build from firing at the wrong hour, not a person from running one deliberately. The trading day, the store and the scan conditions still apply, and the final-close rule still decides whether the data may publish. When a bound is skipped the reason says so, and by which trigger.
Usage: python3 scripts/close_build_gate.py [--root .]"""
import argparse, datetime, json, os, re, sys
from zoneinfo import ZoneInfo
CAIRO = ZoneInfo('Africa/Cairo'); EARLIEST = datetime.time(16, 40); LATEST = datetime.time(21, 0); MIN_SCAN_ROWS = 20
def analysis_date(root):
    """The session the card analysis was computed for, read from fairvalue/card_status.json. '' when it cannot be read.

    One question, asked in one place: the store guard answers "may this run append a session", and this answers "has the
    analysis got that session". They are different questions and until 22 December 2026 only the first was asked.
    """
    try:
        j = json.load(open(os.path.join(root, 'fairvalue/card_status.json')))
    except Exception:
        return ''
    for k in ('computed_for', 'session', 'session_date'):
        v = j.get(k)
        if isinstance(v, str) and len(v) >= 10:
            return v[:10]
    return ''

def blessed(root, session):
    """True when fairvalue/data_publish.json names `session` as checked: the record close-build step 6b writes.

    Added 27 December 2026. The gate asked two questions - may this run append a session, and has the analysis got it -
    and both can be yes while the session was never blessed: close-build's step 2b commits the store with the marker
    UNCHECKED, step 6 checks it and 6b upgrades the same session to checked, and a run that dies between 2b and 6b
    leaves a store no deploy may publish (scripts/publish_marker.py). On 27 December that is exactly what happened: run
    #117 died at 2b, the marker stayed unchecked for 2026-12-27, and every later run declined on 'store already has
    2026-12-27 and the analysis is at 2026-12-27' - so the one run that could have blessed it could never start, and
    twenty daily-build runs then refused to deploy. A missing or unreadable marker reads as not blessed, because a
    blessing nobody can find is not a blessing.
    """
    try:
        j = json.load(open(os.path.join(root, 'fairvalue/data_publish.json')))
    except Exception:
        return False
    return j.get('checked') is True and str(j.get('session') or '')[:10] == session

def intraday_unsettled(root, session):
    """True when the intraday files still carry an in-session reading for `session`, so the after-close pass never settled it.

    THE QUESTION A DATE STAMP CANNOT ANSWER (24 December 2026). On 23 December the store and fairvalue/card_status.json
    both said 2026-12-23, so all six after-close runs declined on "store already has 2026-12-23 and the analysis is at
    2026-12-23" - while signals_prelim.json still said settled false and signals_votes_intraday.json still named
    2026-12-22 as its close at 07:54 the next morning. The stamp was written by the live loop at 14:42, twelve minutes
    after the close, not by an after-close pass. The settle files are written by the pass itself, so they are the one
    state a declined run cannot fake; when they say the session is unsettled, the pass did not run and this run is it.

    Only the session being closed is judged: a file already moved on to a later session is that session's business.
    """
    try:
        p = json.load(open(os.path.join(root, 'signals_prelim.json'), encoding='utf8'))
        v = json.load(open(os.path.join(root, 'signals_votes_intraday.json'), encoding='utf8'))
    except Exception:
        return False
    return bool((p.get('session_date') == session and p.get('settled') is not True) or
                (v.get('session_date') == session and v.get('as_of_close') != session))

def card_date(root):
    """The session the RESULT CARD was computed for, read from result_card.json - the file a reader actually sees.

    Third question, added 2 January 2027 because two were not enough. On 31 December 2026 the store and the analysis
    both reached 2026-12-31, the card stayed on 2026-12-30, and the gate declined all four evening runs on 'store
    already has 2026-12-31 and the analysis is at 2026-12-31'. card_status.json is a STEP's own output (4z3); the card
    is the thing on screen, and a session whose card was never rebuilt is half-built however many steps agree. Four
    green runs published nothing, which is the empty green in its purest form.
    """
    try:
        j = json.load(open(os.path.join(root, 'result_card.json')))
    except Exception:
        return ''
    v = j.get('session_date')
    return v if isinstance(v, str) and len(v) >= 10 else ''

def decide(root, now, trigger=''):
    d = now.date()
    try: hol = set(json.load(open(os.path.join(root, 'egx_holidays.json')))['dates'])
    except Exception: hol = set()
    if d.weekday() in (4, 5) or d.isoformat() in hol: return False, d.isoformat(), 'not a trading day'
    manual = trigger == 'workflow_dispatch'
    if not manual and now.time() < EARLIEST: return False, d.isoformat(), 'before 16:40 Cairo'
    # THE CUTOFF STOPS A SECOND BUILD, NOT THE ONLY ONE (main's ruling, 28 December 2026). Until today an automatic fire at
    # or after 21:00 returned run=false and every build step was skipped - an empty green that looks like work, and the
    # fate of close-build #120 on 27 December, which fired at 21:28 Cairo after the scheduler had already dropped four
    # evening slots. The cutoff now falls through to the conditions a normal run faces: a store that already holds the
    # session and an analysis that holds it too still refuses below, so this can only add a build where there was none,
    # never overwrite a blessed session with a second one. The reason line says it is a late catch-up.
    late = (not manual) and now.time() >= LATEST
    man = json.load(open(os.path.join(root, 'store/manifest.json')))
    top = max((r.get('as_of') or '' for r in man['rows'] if r.get('status') != 'none'), default='')
    if top >= d.isoformat():
        # A store that advanced without its analysis is a half-published session, and refusing every later run is a closed
        # door rather than a guard. On 22 December 2026 the store committed 2026-12-22 in step 2b, the run then died at
        # the card tests, and every later run declined on 'store already has 2026-12-22' - so the analysis could never
        # catch up and the cards stayed on the 20th while the prices were on the 22nd. This branch keeps the store guard's
        # own job exactly (it can only be reached when the store already holds the session, so nothing is appended twice)
        # and asks the second question in the same breath. When the analysis has the session too, the answer is unchanged.
        an = analysis_date(root)
        if not (an and an < top):
            if intraday_unsettled(root, top):
                return True, d.isoformat(), ('store and analysis both claim %s, but the intraday files were never settled '
                                             'for it: the after-close pass did not run, so this run is that pass and not a '
                                             'second build' % top)
            if not blessed(root, top):
                return True, d.isoformat(), ('store and analysis both claim %s, but fairvalue/data_publish.json does not '
                                             'name it checked: no run has blessed this session, so this run is the one '
                                             'that can, not a second build' % top)
            # AND THE CARD'S OWN SESSION MUST MATCH THE STORE'S (main, 2 January 2027). Declining on the analysis alone
            # shut the door on 31 December with the card a session behind: the store and the analysis held 2026-12-31,
            # the card held 2026-12-30, and every later run declined. A card behind the store reopens the door, and once
            # it catches up the decline returns, so this is self-limiting and cannot spin.
            card = card_date(root)
            if not card or card < top:
                return True, d.isoformat(), ('store has %s and the analysis has %s, but the card is at %s: the card was '
                                             'never rebuilt for this session, so this run is that rebuild and not a second '
                                             'build' % (top, an or 'unknown', card or 'missing'))
            return False, d.isoformat(), ('nothing to build: store %s, analysis %s, card %s all hold this session'
                                          % (top, an or 'unknown', card))
        return True, d.isoformat(), (('late catch-up after 21:00 Cairo: ' if late else '') +
                                     'store already has %s but the analysis is at %s: this run is the analysis, not a '
                                     'second build' % (top, an))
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
def decline_verdict(root, reason, session, timeok=None):
    """What a DECLINED gate means, and whether the run may call itself a pass.

    A run whose every build step is skipped reports success, and a person reads that as "nothing is wrong" (main,
    24 December 2026: four sessions of that, 22 and 23 December among them). A decline is honest only when the gate was
    right not to build: a non-trading day, outside the window, or a session the settle files PROVE was already built -
    proved, not inferred from two dates matching, because two dates matching is what produced the silent days. Every
    other decline means work that should have happened did not, and the run must go red and name it.

    timeok is the gate's own separate answer to "was this run inside the 16:40-21:00 window", and it is passed in
    rather than assumed: on 27 December 2026 a manual dispatch at 08:50 was declined on the scan, and this function
    reported it as "the gate declined on a trading day inside the window" - a sentence about a population the run was
    not in, teaching the next reader something false about the gate. The reason is now quoted as the gate wrote it,
    and the window is named only when timeok says the run was outside it.

    Returns (honest, text).
    """
    r = (reason or '').strip()
    if not r:
        return True, 'the gate produced no reason: nothing to judge here, and the gate step itself decides that run'
    for honest in ('not a trading day', 'before 16:40 Cairo', 'after 21:00 Cairo'):
        if r.startswith(honest):
            return True, 'honest decline: %s (window: timeok=%s)' % (r, timeok)
    # NO SCAN FOR TODAY IS TWO DIFFERENT FACTS (main, 30 December 2026). At 09:32 on 30 December a hand dispatch met
    # "the post-close scan for 2026-12-30 is not in tv_close_hist.json yet (0 rows)" and this function called it a defect:
    # the session had not opened, so a scan for it could not exist, and the run went red for doing exactly what it was
    # asked to do. Inside the window the same reason IS a defect - the scan should be there and is not - so the answer
    # depends on timeok, which is the gate's own separate answer to "was this run inside 16:40-21:00". A decline this
    # function cannot place still goes red; what changed is that it no longer calls the pre-window case a fault.
    if r.startswith('the post-close scan for') and timeok is False:
        return True, ('honest decline: %s - and this run was outside the 16:40-21:00 window (timeok=false), so a scan '
                      'for today could not exist yet and nothing was due to happen' % r)
    if r.startswith('store already has'):
        m = re.search(r'store already has (\d{4}-\d{2}-\d{2}) and the analysis is at (\d{4}-\d{2}-\d{2})', r)
        if m:
            top, analysis = m.group(1), m.group(2)
            if top == analysis:
                try:
                    p = json.load(open(os.path.join(root, 'signals_prelim.json'), encoding='utf8'))
                except Exception:
                    p = {}
                if p.get('session_date') == top and p.get('settled') is True:
                    return True, ('honest decline: %s, and the settle files name %s as settled - the after-close pass '
                                  'for that session ran' % (r, top))
                return False, ('the store and the analysis both claim %s but the settle files do not record that session '
                               'as settled: the pass that should have settled it did not run (%s)' % (top, r))
        return False, 'a decline this check cannot account for: %s' % r
    outside = '' if timeok is not False else (' - and this run was outside the 16:40-21:00 window, where a manual '
                                              'dispatch is exempt from both bounds')
    return False, 'the gate declined: %s%s' % (r, outside)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default='.')
    ap.add_argument('--backfill', default='', help='append one skipped session; validated against the store, the scan and the settlement rule')
    ap.add_argument('--decline', action='store_true',
                    help='judge a declined gate from GATE_RUN/GATE_SESSION/GATE_REASON and exit 1 when the decline was not honest')
    a = ap.parse_args()
    if a.decline:
        gate_run = (os.environ.get('GATE_RUN') or '').strip().lower()
        if gate_run != 'false':
            print('the gate did not decline (run=%r): nothing to judge' % gate_run)
            return 0
        _t = (os.environ.get('GATE_TIMEOK') or '').strip().lower()
        timeok = {'true': True, 'false': False}.get(_t)
        honest, text = decline_verdict(os.path.abspath(a.root), os.environ.get('GATE_REASON', ''), os.environ.get('GATE_SESSION', ''), timeok)
        print(('OK: ' if honest else 'FAIL: ') + text)
        return 0 if honest else 1
    now = datetime.datetime.fromisoformat(os.environ['FAKE_NOW']).replace(tzinfo=CAIRO) if os.environ.get('FAKE_NOW') else datetime.datetime.now(CAIRO)
    run, session, reason = (decide_backfill(os.path.abspath(a.root), a.backfill, now) if a.backfill
                            else decide(os.path.abspath(a.root), now, os.environ.get('GITHUB_EVENT_NAME', '')))
    # TIMEOK IS SEPARATE FROM RUN, and the difference cost the 23 December build (main, 23 December 2026). `run` answers
    # "do the whole build now", and it is false for several reasons: too early, too late, not a trading day, or already
    # built. The per-code repair (2c) and its contract check (2c2) exist for the already-built case, so they cannot use
    # `run` - but they were written to fire whenever a session existed, so on 23 December at 16:28 Cairo, twelve minutes
    # before the window opened, the gate said "before 16:40 Cairo", the store steps were skipped, 2c repaired codes out of
    # a store that had not been extended, and 2c2 failed the whole run on a contract that could not hold yet. timeok is
    # true only inside the window on a trading day, so the repair runs when the store work could legitimately have run.
    try: _hol = set(json.load(open(os.path.join(a.root, 'egx_holidays.json')))['dates'])
    except Exception: _hol = set()
    timeok = now.date().weekday() not in (4, 5) and now.date().isoformat() not in _hol and EARLIEST <= now.time() < LATEST
    out = 'run=%s\nsession=%s\nreason=%s\ntimeok=%s' % (str(run).lower(), session, reason, str(timeok).lower()); print(out)
    if os.environ.get('GITHUB_OUTPUT'): open(os.environ['GITHUB_OUTPUT'], 'a').write(out + '\n')
if __name__ == '__main__': sys.exit(main())
