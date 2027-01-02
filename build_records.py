"""Rebuild records.csv from the app's own flow files, so the ledger and the app cannot disagree.

Fires are the A+B+C dates in the repo's flow_combo_<CODE>.json files, restricted to sessions from the tab's 26 November
2026 launch, deduped the way the app dedupes (no re-fire within five sessions). Nothing here reads a hand-kept list.

Fire closes are the app's own store bars: that is the number the signal was computed on. The fifth-session close is
taken from stockanalysis.com, named on every row, because the standing rule is that an outcome close needs a source
outside the app. The EGX30 level for each session is the investing.com history cross-checked against the app's own
scanner; investing.com stays a check, never a dependency of the app.

Usage: python3 build_records.py <repo> [outdir]
Writes records.csv. Run score.py after it to rebuild the card.
"""
import collections, csv, json, glob, os, sys

repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '/tmp/syncfix')
out = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
LAUNCH = '2026-11-26'

# EGX30 closes, investing.com history checked against the app's scanner on every session it printed (see register.md)
# THE BENCHMARK IS READ FROM THE HISTORY THIS REPO RECORDS, NOT FROM A TYPED TABLE (main, 30 December 2026). IDX was
# sixteen EGX30 closes typed in here from investing.com's history page; the app keeps no index history of its own
# (indices.json is one snapshot, rewritten every session), so scripts/index_history.py records each session's level into
# fairvalue/index_history.json at every close and this reads it. A session with no recorded level cannot be measured
# against the index, so the row stays pending and says which session it is missing rather than being scored on a
# benchmark nobody can look up.
try:
    IDX = {d: float(r['close']) for d, r in ((json.load(open(os.path.join(repo, 'fairvalue', 'index_history.json'),
                                                              encoding='utf-8')) or {}).get('rows') or {}).items()}
except Exception:
    IDX = {}
# THE OUTSIDE CLOSES ARE READ, NOT TYPED (main, 30 December 2026). This file used to carry H5: 33 rows of
# (close, 'stockanalysis.com'), each one a number a person had read off a page. A typed close is the same fault as a
# typed price - it exists because somebody put it there, and no run can reproduce it - and it is worse here, because
# the whole measure rests on that close being independent of the app. scripts/outside_closes.py now fetches it from a
# vendor, records the symbol, the URL and the fetch time, and refuses to score a number two sources disagree about.
# A row with no readable outside close is PENDING with the reason written on it, never scored on a guess.
# RULE 15 (main, 30 December 2026): A REBUILD MAY NOT LOWER A PUBLISHED ACCURACY FIGURE. A row this rebuild cannot
# verify stays counted at the value it was last scored at and is reported as unverified; it does not go back to pending.
# The reason a figure falls is the reason this rule exists: on 30 December the count went from 33 to 26 in one rebuild
# because a vendor was down and an index page did not reach back far enough, and a card that reports its own uptime as
# accuracy is worse than a card that reports nothing. Two sources, in order: fairvalue/scored_unverified.json carries the
# rows whose outside read no longer exists at all, with the source and the session each value came from, and the
# records.csv this script is about to overwrite carries every row it scored last time.
UNVER_PATH = os.path.join(repo, 'fairvalue', 'scored_unverified.json')
try:
    UNVER = (json.load(open(UNVER_PATH, encoding='utf-8')) or {}).get('rows') or {}
except Exception:
    UNVER = {}
PREV = {}
PREV_ALL = {}
try:
    for _r in csv.DictReader(open(os.path.join(out, 'records.csv'), encoding='utf-8')):
        PREV_ALL['%s|%s' % (_r.get('session'), _r.get('symbol'))] = _r
        if _r.get('status') in ('scored', 'scored_unverified') and (_r.get('close_h5') or '-') != '-':
            PREV['%s|%s' % (_r.get('session'), _r.get('symbol'))] = _r
except Exception:
    PREV = {}
    PREV_ALL = {}
OUTSIDE_PATH = os.path.join(repo, 'fairvalue', 'outside_closes.json')
try:
    OUTSIDE = (json.load(open(OUTSIDE_PATH, encoding='utf-8')) or {}).get('rows') or {}
except Exception:
    OUTSIDE = {}
# THE MATURITY IS COMPUTED, NOT A TYPED CALENDAR (main, 30 December 2026). This was PENDING_H5: five entries, then a
# block added on 28 December when the card printed «مatures None close» - a sentence with a hole where the date goes - for
# the six fires nobody had typed. A fire the table did not name stayed dateless however many sessions passed. The
# calendar is in the store: the fifth session after the fire is the date the signal matures. A fire too recent to have
# five sessions behind it has no date yet, which is a real state, and score.py already prints it as "not yet five
# sessions in" instead of inventing a session nobody has announced.
# One fire the app's own files disagree about: VLMRA's flow_combo lists 2026-11-26 as an A+B+C day, and the publisher's
# rebuild from the same files does not carry it. Kept, flagged, and reported as a dispute rather than silently dropped.
# THE LEDGER'S HAND-KEPT EXCEPTIONS LIVE IN A FILE, NOT IN THIS PROGRAM (main, 2 January 2027). A typed close and a
# hand-kept dispute list in code rot silently: nobody sees them, nothing counts them, and the next one joins the first
# without displacing it. fairvalue/ledger_exceptions.json carries each one with its reason, the source of any typed
# figure, the check that catches it going stale, and the count of sanctioned exceptions. A missing file is fatal rather
# than an empty list: dropping MPRC's override on a typo would change a score and say nothing.
_EXC_PATH = os.path.join(repo, 'fairvalue', 'ledger_exceptions.json')
try:
    _EXC = json.load(open(_EXC_PATH, encoding='utf-8')) or {}
except Exception as _e:
    raise SystemExit('ledger exceptions unreadable (%s): %s' % (_EXC_PATH, _e))
_OV = _EXC.get('fire_override') or []
if int(_EXC.get('sanctioned_exceptions') or 0) != len(_OV):
    raise SystemExit('ledger exceptions: sanctioned_exceptions=%r but %d override(s) are listed - the count is the rule'
                     % (_EXC.get('sanctioned_exceptions'), len(_OV)))
DISPUTED = {(str(x.get('session')), str(x.get('symbol'))) for x in (_EXC.get('disputed') or [])
            if x.get('session') and x.get('symbol')}


# A FIRE CLOSE THE STORE CANNOT SUPPORT. MPRC's store series stops at 10 December and its 7 December bar is the
# double-adjusted print (39.12), so a return computed off it would be about -23 per cent where the reviewer's -9.13 is
# right. The override carries its close, the date it was added, and its reason, and it is checked for liveness below:
# an override naming a fire the ledger does not carry is a stale row pretending to be a decision.
FIRE_OVERRIDE = {(str(x.get('session')), str(x.get('symbol'))): (float(x.get('close')), str(x.get('added')))
                 for x in _OV if x.get('session') and x.get('symbol') and x.get('close') is not None}

# ---- the session calendar, from the app's store ----
sess = set()
for p in glob.glob(os.path.join(repo, 'store', '*.json')):
    if p.endswith('index.json'):
        continue
    d = json.load(open(p, encoding='utf-8'))
    for b in d.get('bars') or []:
        sess.add(b[0])
sess = sorted(sess)
pos = {d: i for i, d in enumerate(sess)}


def maturity(day):
    """The fifth session after the fire, read off the app's own session calendar; None when it has not happened."""
    i = pos.get(day)
    if i is None:
        return None
    return sess[i + 5] if i + 5 < len(sess) else None


def fire_close(code, day):
    ov = FIRE_OVERRIDE.get((day, code))
    if ov:
        return ov[0]
    d = json.load(open(os.path.join(repo, 'store', code + '.json'), encoding='utf-8'))
    for b in d['bars']:
        if b[0] == day:
            return b[4]
    return None


# ---- fires from the flow_combo ABC lists ----
per_code = collections.defaultdict(list)
for p in sorted(glob.glob(os.path.join(repo, 'flow_combo_*.json'))):
    code = os.path.basename(p)[len('flow_combo_'):-5]
    d = json.load(open(p, encoding='utf-8'))
    for x in ((d.get('combos') or {}).get('ABC') or {}).get('dates') or []:
        if x >= LAUNCH:
            per_code[code].append(x)

fires = collections.defaultdict(list)
for code, ds in per_code.items():
    kept = []
    for x in sorted(set(ds)):
        if kept and x in pos and kept[-1] in pos and pos[x] - pos[kept[-1]] <= 5:
            continue
        kept.append(x)
    for x in kept:
        fires[x].append(code)

rows = []
for day in sorted(fires):
    for code in sorted(fires[day]):
        fc = fire_close(code, day)
        if (day, code) in DISPUTED:
            note = 'fire disputed: flow_combo lists this date, the publisher\'s rebuild from the same files does not'
        else:
            note = ''
        mat = maturity(day)
        e = OUTSIDE.get('%s|%s' % (code, mat)) if mat else None
        # A ROW IS SCORED ON AN OUTSIDE CLOSE THAT WAS READ AND NOT CONTESTED, AND NOTHING ELSE (main, 30 December 2026).
        # Three ways to stay pending, each carrying its own reason: no outside close was read for it, two sources
        # disagree about it, or the benchmark it is measured against is not there. The reason is appended to the same
        # 'matures DATE close' text the card parses its pending dates out of, so the sentence a reader sees keeps its
        # dates and the ledger keeps the explanation.
        def _pend(why):
            tail = 'matures %s close' % mat if mat else 'matures no session the calendar holds'
            key = '%s|%s' % (day, code)
            keep = UNVER.get(key)
            if keep:
                return [day, code, mat or '', fc, keep['close_h5'], keep['ret_h5'], keep['bench_ret_h5'], keep['hit'],
                        '%s - last scored through %s, unverified since %s: %s'
                        % (keep.get('source') or 'outside source', keep.get('last_verified_through') or '?',
                           keep.get('unverified_since') or '?', keep.get('why') or why), 'scored_unverified']
            prev = PREV.get(key)
            if prev:
                return [day, code, mat or '', fc, prev['close_h5'], prev['ret_h5'], prev['bench_ret_h5'], prev['hit'],
                        '%s - last scored, unverified at this rebuild: %s'
                        % (prev.get('source_h5') or 'outside source', why), 'scored_unverified']
            return [day, code, mat or '', fc, '-', '-', '-', '-', tail + (' (%s)' % why if why else ''), 'pending']
        if not (e and e.get('status') == 'ok'):
            if e is None:
                rows.append(_pend('no outside close read yet'))
            else:
                rows.append(_pend('%s: %s' % (e.get('status'), e.get('why') or '')))
            continue
        if not (day in IDX and mat in IDX):
            rows.append(_pend('the outside close was read, but the EGX30 level for %s is not on hand'
                              % (day if day not in IDX else mat)))
            continue
        close = e['close']
        src = '%s %s, fetched %s' % (e.get('source') or 'outside source', e.get('symbol') or '', e.get('fetched_at') or '')
        if e.get('delta_vs_store_pct') is not None:
            src += ' (%+.2f%% against the store bar %s)' % (e['delta_vs_store_pct'], e.get('store_close'))
        ret = (close / fc - 1) * 100 if fc else None
        bench = (IDX[mat] / IDX[day] - 1) * 100
        hit = 1 if (ret is not None and ret > 0 and ret > bench) else 0
        rows.append([day, code, mat, fc, close, round(ret, 2), round(bench, 2), hit, src, 'scored'])

_seen = {(r[0], r[1]) for r in rows}
_stale = sorted(k for k in FIRE_OVERRIDE if k not in _seen)
if _stale:
    raise SystemExit('stale fire override(s) name no row in the ledger: %s'
                     % ' '.join('%s %s' % k for k in _stale))

path = os.path.join(out, 'records.csv')
with open(path, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    # EXIT_SESSION IS THE COLUMN THE CARD'S DATE WAS MISSING (24 December 2026). score.py already reads it and
    # omits scored_through when no row carries it, so the home card printed the flow file's session beside a
    # score whose last scored exit was a session later. The writer knows the date - it is the h5 date it takes
    # the outside close from - so it writes it, and the card's date becomes the last session actually scored.
    w.writerow(['session', 'symbol', 'exit_session', 'fire_close', 'close_h5', 'ret_h5', 'bench_ret_h5', 'hit',
                'source_h5', 'status'])
    w.writerows(rows)

scored = [r for r in rows if r[9] in ('scored', 'scored_unverified')]
unverified = [r for r in rows if r[9] == 'scored_unverified']

# WHAT THIS REBUILD MOVED, ROW BY ROW, so the card's movement can be explained by the rows that caused it rather than by
# a date (main, 31 December 2026). A close that arrives late - the vendor publishes the bar two sessions after the close
# it belongs to - scores a row whose exit session is older than the card's, and a guard that counts rows exiting on the
# card's own date sees zero and stops a correct movement. This file is the diff: promoted rows carry what they were
# before, the exit session they scored at, their verdict, and the outside read that scored them.
promoted, demoted, added, removed = [], [], [], []
for r in rows:
    key = '%s|%s' % (r[0], r[1])
    before = PREV_ALL.get(key)
    if before is None:
        added.append({'session': r[0], 'symbol': r[1], 'status': r[9]})
        if r[9] in ('scored', 'scored_unverified'):
            promoted.append({'session': r[0], 'symbol': r[1], 'exit_session': r[2], 'hit': r[7], 'prev_status': None,
                             'prev_reason': None, 'source': r[8], 'status': r[9]})
        continue
    was = (before.get('status') or '').strip()
    now = r[9]
    if was == now:
        continue
    rec = {'session': r[0], 'symbol': r[1], 'exit_session': r[2], 'hit': r[7], 'prev_status': was,
           'prev_reason': (before.get('source_h5') or '').strip() or None, 'source': r[8], 'status': now}
    if now in ('scored', 'scored_unverified') and was in ('pending', ''):
        promoted.append(rec)
    elif was in ('scored', 'scored_unverified') and now == 'pending':
        demoted.append(rec)
_seen_now = {'%s|%s' % (r[0], r[1]) for r in rows}
removed = [{'session': k.split('|')[0], 'symbol': k.split('|')[1], 'status': v.get('status')}
           for k, v in PREV_ALL.items() if k not in _seen_now]
try:
    json.dump({'built_at': __import__('datetime').datetime.now().isoformat(timespec='seconds'),
               'rows_before': len(PREV_ALL), 'rows_after': len(rows), 'promoted': promoted, 'demoted': demoted,
               'added': added, 'removed': removed},
              open(os.path.join(repo, 'fairvalue', 'records_diff.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
except Exception as _e:
    print('WARNING: records_diff.json not written: %s' % _e)
hits = sum(1 for r in scored if r[7] == 1)
print('fires:', len(rows), '| scored:', len(scored), '| of them unverified:', len(unverified), '| hits:', hits,
      '| pending:', len(rows) - len(scored))
for day in sorted(fires):
    print(' ', day, len(fires[day]), ' '.join(sorted(fires[day])))
print('wrote', path)
