#!/usr/bin/env python3
"""egx30_history_append.py - add ONE session close to egx30_history.json, read from egx30_level.json. Standard library only.

WHY THIS EXISTS: egx30_history.json is the backfilled daily EGX30 close history (1998-01-01 onward, one keyed date per
session). The backfill was a single TradingView pull on 2027-01-01. Without an append the file stops at that day and
every later 5-session comparison silently falls back to a stale index. egx30_level.json is already refreshed every
session, so the append costs one read: take its EGX30 level, add one keyed date.

CALLER: the close build, once per session, AFTER scripts/egx30_level.py has written egx30_level.json for that session
(the level file carries kind='close' only when the scanner's own tick reached the 14:30 Cairo close). This script is the
ONLY writer of egx30_history.json after the backfill. It appends and never rewrites a stored close, so a wrong level
cannot quietly replace a good one: it either adds a new date or refuses.

    python3 scripts/egx30_history_append.py [--level egx30_level.json] [--history egx30_history.json] [--session YYYY-MM-DD] [--dry-run]

Exit codes: 0 appended, or nothing to do (the session is already stored); 1 refused (the file is left byte-identical).
Refusals: the level is a mid-session tick rather than a close, the level file is on a different session than the one
--session names, the date is at or before the last stored session, the
date is a Friday or Saturday (the EGX week is Sunday-Thursday), the level is missing or not a positive number, or the
level moved more than MAX_JUMP from the last stored close. A refusal prints one line saying which rule stopped it.
"""
import json, os, sys, tempfile
from datetime import date, datetime, timezone

MAX_JUMP = 0.12          # same tolerance egx30_level.py uses against its own stored level
WEEKEND = (4, 5)         # Friday, Saturday: the exchange is shut
GAP_NOTE_2011 = 'exchange closed (2011 uprising)'
GAP_NOTE = 'exchange closed (holiday cluster)'
GAP_NOTE_NEW = 'no session stored in this window; check the exchange calendar before calling it a closure'


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def write_atomic(path, obj):
    """Write beside the target and rename, so a half-written file is never left in the repo."""
    d = os.path.dirname(os.path.abspath(path)) or '.'
    fd, tmp = tempfile.mkstemp(dir=d, prefix='.egx30_hist_', suffix='.json')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(obj, f, indent=1, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def gaps_of(ds, known=None):
    """Gaps over a week. A gap already recorded keeps its note; a NEW one says only what is known, because a ten-day gap
    that appears during an append is not automatically a holiday - someone has to check the exchange calendar first."""
    known = known or {}
    out = []
    for a, b in zip(ds, ds[1:]):
        n = (date.fromisoformat(b) - date.fromisoformat(a)).days
        if n > 7:
            note = known.get((a, b))
            if not note:
                note = GAP_NOTE_2011 if a == '2011-01-27' else GAP_NOTE_NEW
            out.append({'from': a, 'to': b, 'calendar_days': n, 'note': note})
    return out
    return out


def refresh_coverage(hist):
    """coverage is derived from the closes, never carried forward by hand."""
    ds = sorted(hist['closes'])
    by_year = {}
    for d in ds:
        by_year[d[:4]] = by_year.get(d[:4], 0) + 1
    cov = hist.get('coverage') or {}
    cov['first_session'] = ds[0]
    cov['last_session'] = ds[-1]
    cov['sessions'] = len(ds)
    cov['sessions_by_year'] = {k: by_year[k] for k in sorted(by_year)}
    known = {(g.get('from'), g.get('to')): g.get('note') for g in (cov.get('gaps_over_7_calendar_days') or [])}
    cov['gaps_over_7_calendar_days'] = gaps_of(ds, known)
    hist['coverage'] = cov
    return cov


def main(argv):
    args = {'--level': 'egx30_level.json', '--history': 'egx30_history.json', '--session': ''}
    dry = '--dry-run' in argv
    it = iter(argv)
    for a in it:
        if a in args:
            try:
                args[a] = next(it)
            except StopIteration:
                raise SystemExit('egx30_history_append: %s needs a path' % a)
        elif a == '--dry-run':
            continue
        else:
            raise SystemExit('egx30_history_append: unknown argument %s' % a)

    hist = load(args['--history'])
    lvl = load(args['--level'])
    closes = hist.get('closes') or {}
    if not closes:
        raise SystemExit('egx30_history_append: %s holds no closes' % args['--history'])

    e = ((lvl.get('indices') or {}).get('EGX30')) or {}
    level = e.get('level')
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if not num(level) or level <= 0:
        print('refused: egx30_level.json has no usable EGX30 level'); return 1
    d = str(e.get('date') or '')
    try:
        day = date.fromisoformat(d)
    except ValueError:
        print('refused: EGX30 entry carries no usable date (%r)' % d); return 1
    # THE RUN NAMES THE SESSION IT IS BUILDING, and this check comes before every other: without it a level file that
    # step 4b failed to refresh looks exactly like a session already appended, the append says "nothing to do", and the
    # history quietly misses the day. The workflow passes its gate's session, so a stale level file fails loudly.
    if args['--session'] and d != args['--session']:
        print('refused: egx30_level.json is on %s but this run is building %s; the close level step did not write this session'
              % (d, args['--session'])); return 1
    if day.weekday() in WEEKEND:
        print('refused: %s is a %s; the exchange is shut' % (d, day.strftime('%A'))); return 1
    # ALREADY STORED IS A PASS WHATEVER THE LEVEL FILE SAYS NOW. A rerun, or a session the backfill already covers, needs
    # no write, and its level file may have been rewritten since with a mid-session tick (31 December 2026: the scanner's
    # last tick for that session is 14:29:59, so kind is 'live' on a close the history already holds at 51,328.8).
    # Refusing there would turn a rerun red over a number that is already correct and never needed appending.
    if d in closes:
        print('nothing to do: %s is already stored at %s' % (d, closes[d])); return 0
    if e.get('kind') != 'close':
        # A mid-session level is a "snapshot" in the app's words, not the session's close; storing it would freeze a
        # number the exchange never published as the day's close.
        print('refused: EGX30 level is %r (as_of %s), not a close; the close build must run after the 14:30 tick'
              % (e.get('kind') or 'unknown', e.get('as_of') or 'no tick')); return 1

    last = max(closes)
    if d < last:
        print('refused: %s is older than the last stored session %s; this file only appends' % (d, last)); return 1

    close = round(float(level), 2)
    prev = closes[last]
    jump = close / prev - 1
    if abs(jump) > MAX_JUMP:
        print('refused: %s at %.2f is %+.2f%% from the last stored close %.2f on %s (limit %.0f%%); check the level before storing it'
              % (d, close, jump * 100, prev, last, MAX_JUMP * 100)); return 1

    rec = {
        'session': d, 'close': close,
        'from': os.path.basename(args['--level']), 'kind': e.get('kind'), 'phase': lvl.get('phase'),
        'level_as_of': e.get('as_of'), 'level_file_fetched_at_utc': lvl.get('fetched_at_utc'),
        'prev_session': last, 'prev_close': prev, 'chg_pct': round(jump * 100, 2),
        'appended_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
    }
    if dry:
        print('dry run: would append %s %s (prev %s %s, %+.2f%%)' % (d, close, last, prev, jump * 100)); return 0

    closes[d] = close
    hist['closes'] = {k: closes[k] for k in sorted(closes)}
    hist.setdefault('appends', []).append(rec)
    cov = refresh_coverage(hist)
    write_atomic(args['--history'], hist)
    print('appended %s %s (%+.2f%% from %s %s); sessions now %d, last %s'
          % (d, close, jump * 100, last, prev, cov['sessions'], cov['last_session']))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
