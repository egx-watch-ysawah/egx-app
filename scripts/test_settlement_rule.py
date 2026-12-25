#!/usr/bin/env python3
"""test_settlement_rule.py: a bar may not be stored as a close until its session has settled, and every writer that can
land a bar in store/CODE.json must apply that test to the bar's OWN recorded time.

The rule was proved once by hand in a scratch tree on 25 December 2026, and a rule proved once by a person lasts until
that person is not there. This suite is the proof in the repo: it builds its own trees, runs each writer as the build
runs it, and asserts on store/CODE.json.

The five writers, and what each is asserted to do:
  store_extend_session.py, the scan path      refuses the whole run (exit 3) on a scan built before 15:30 Cairo
  store_extend_session.py, the fetch path     refuses the bar when the fetch's own recorded time is missing or early
  store_extend_session.py --repair (step 2c)  refuses the bar on the fetch's own recorded time, and recomputes volume_final
  corporate_action_restate.py (step 2b2)      refuses to carry a bar into post-action units when its segment records a
                                              fetch time before that session's settlement
  held_five_segment.py                        refuses without --fetched, and refuses a --fetched before the settlement

ASSERTS ON store/CODE.json ONLY. The trees this builds have no node_modules, so nothing here rebuilds store/index.json
and nothing here is a build: a green run says the writers refuse, not that the site is well. It says so in its own output
so a green line is never read as a green build. (main, 25 December 2026)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from final_close_rule import is_final  # noqa: E402
S = os.path.join(HERE, 'store_extend_session.py')
RESTATE = os.path.join(HERE, 'corporate_action_restate.py')
HELD_FIVE = os.path.join(HERE, 'held_five_segment.py')

SESSION = '2026-12-24'          # the session being appended; 2026-12-23 is the session before it
PRE = '2026-12-24T15:26:55+02:00'   # a scan built before the close, the shape of 16 December
POST = '2026-12-24T16:18:49+02:00'  # the same session, after settlement
FETCH_PRE = '2026-12-24T15:10:00+02:00'
FETCH_POST = '2026-12-24T16:31:00+02:00'

N = 0


def dump(o):
    return json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def check(cond, what):
    global N
    N += 1
    if not cond:
        print('FAIL: %s' % what)
        raise AssertionError(what)
    print('ok %2d  %s' % (N, what))


def tree(built=POST, seg_fetched='2026-12-23T16:00:00+02:00', ca=None, market_ahead=False):
    """A store of one code, three settled bars to 2026-12-23, and a scan day for 2026-12-24."""
    root = tempfile.mkdtemp(prefix='settle-')
    os.makedirs(os.path.join(root, 'store'))
    os.makedirs(os.path.join(root, 'fairvalue'))
    bars = [['2026-12-21', 10.0, 10.1, 9.9, 10.0, 1000],
            ['2026-12-22', 10.0, 10.15, 9.95, 10.1, 1100],
            ['2026-12-23', 10.1, 10.25, 10.05, 10.2, 1200]]
    seg = {'source': 'TradingView', 'from': '2026-12-21', 'to': '2026-12-23', 'bars': 3, 'as_of': '2026-12-23',
           'via': 'TradingView chart fetch', 'fetched_at': seg_fetched, 'volume_final': True}
    store = {'code': 'TSTA', 'status': 'normal', 'source': 'TradingView', 'as_of': '2026-12-23',
             'fetched_at': seg_fetched, 'segments': [seg], 'bars': bars, 'bars_count': 3, 'historyCount': 3,
             'name': 'Test A', 'currency': 'EGP', 'limits': [], 'notes': []}
    open(os.path.join(root, 'store', 'TSTA.json'), 'w', encoding='utf8').write(dump(store))
    man = {'rows': [{'code': 'TSTA', 'status': 'normal', 'source': 'TradingView', 'as_of': '2026-12-23', 'bars': 3,
                     'segments': [{'source': 'TradingView', 'from': '2026-12-21', 'to': '2026-12-23', 'bars': 3,
                                   'as_of': '2026-12-23'}]}]}
    if market_ahead:
        # the repair's own case: the MARKET is current at 2026-12-24 and one code is behind it. top comes from the
        # manifest's newest row, so without a second row there is no session to fill and the repair correctly does nothing.
        man['rows'].append({'code': 'TSTB', 'status': 'normal', 'source': 'TradingView', 'as_of': '2026-12-24', 'bars': 4,
                            'segments': [{'source': 'TradingView', 'from': '2026-12-21', 'to': '2026-12-24', 'bars': 4,
                                          'as_of': '2026-12-24'}]})
    open(os.path.join(root, 'store', 'manifest.json'), 'w', encoding='utf8').write(dump(man))
    # store_as_of_max reads store/index.json: the extend's market-level adjacency guard needs it to see 2026-12-23
    open(os.path.join(root, 'store', 'index.json'), 'w', encoding='utf8').write(dump({'as_of_max': '2026-12-23'}))
    open(os.path.join(root, 'store', 'session_extend_report.json'), 'w', encoding='utf8').write(
        json.dumps({'date': '2026-12-23', 'extended_count': 0, 'extended': {}, 'created_count': 0, 'created': {},
                    'excluded_count': 0, 'excluded': {}}, ensure_ascii=False, indent=1))
    hist = {'days': {SESSION: {'built': built, 'rows': {'TSTA': [10.2, 10.3, 10.15, 10.25, 1300]}}}}
    open(os.path.join(root, 'tv_close_hist.json'), 'w', encoding='utf8').write(dump(hist))
    open(os.path.join(root, 'egx_holidays.json'), 'w', encoding='utf8').write(dump({'dates': []}))
    open(os.path.join(root, 'company_names.json'), 'w', encoding='utf8').write(dump({'TSTA': 'Test A'}))
    open(os.path.join(root, 'stock_currency.json'), 'w', encoding='utf8').write(
        dump({'stocks': [{'code': 'TSTA', 'currency': 'EGP'}]}))
    open(os.path.join(root, 'fairvalue', 'corporate_actions.json'), 'w', encoding='utf8').write(
        dump({'rows': ({'TSTA': ca} if ca else {})}))
    return root


def fetch_file(root, fetched_at=None, times=None, close=10.25):
    doc = {'rows': {'TSTA': [{'date': SESSION, 'open': 10.2, 'high': max(10.3, close), 'low': min(10.15, close),
                              'close': close, 'volume': 1300}]}}
    if fetched_at is not None:
        doc['fetched_at'] = fetched_at
    if times is not None:
        doc['times'] = times
    p = os.path.join(root, 'fetch.json')
    open(p, 'w', encoding='utf8').write(dump(doc))
    return p


def run(args):
    r = subprocess.run([sys.executable] + args, cwd=REPO, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def store_bytes(root):
    return open(os.path.join(root, 'store', 'TSTA.json'), encoding='utf8').read()


def bars_of(root):
    # the bars, not the whole file: a run that excludes a code still writes the per-code continuity record into the
    # store file, and that record is not a bar. What must not move is the series.
    return dump(store(root)['bars'])


def store(root):
    return json.loads(store_bytes(root))


def case_extend_scan_refuses():
    root = tree(built=PRE)
    before = store_bytes(root)
    rc, out = run([S, SESSION, '--root', root])
    check(rc == 3, 'extend: a scan built at %s refuses the run (exit 3)' % PRE)
    check('scan_built_before_settlement' in out, 'extend: the refusal names scan_built_before_settlement')
    check(store_bytes(root) == before, 'extend: the refused run wrote nothing to store/TSTA.json')
    shutil.rmtree(root, ignore_errors=True)


def case_extend_scan_writes():
    root = tree(built=POST)
    rc, out = run([S, SESSION, '--root', root])
    f = store(root)
    check(rc == 0, 'extend: the same tree with the scan built at %s writes (exit 0)' % POST)
    check(f['as_of'] == SESSION, 'extend: the store advances to %s' % SESSION)
    check(f['segments'][-1]['fetched_at'] == POST, 'extend: the bar is stamped with the scan build time on the scan path')
    check(f['segments'][-1]['volume_final'] is True, 'extend: the scan-path bar is final')
    shutil.rmtree(root, ignore_errors=True)


def case_extend_fetch_uses_the_fetch_clock():
    root = tree(built=POST)
    p = fetch_file(root, fetched_at=FETCH_POST)
    rc, out = run([S, SESSION, '--root', root, '--fetch', p])
    f = store(root)
    check(rc == 0 and f['as_of'] == SESSION, 'extend: a fetch taken at %s appends the bar' % FETCH_POST)
    check(f['segments'][-1]['fetched_at'] == FETCH_POST,
          'extend: the bar from the fetch is stamped with the FETCH time, not the scan build time')
    check(f['segments'][-1]['volume_final'] is True, 'extend: that bar is final')
    shutil.rmtree(root, ignore_errors=True)


def case_extend_fetch_refuses_pre_settlement():
    root = tree(built=POST)
    before = bars_of(root)
    p = fetch_file(root, fetched_at=FETCH_PRE)
    rc, out = run([S, SESSION, '--root', root, '--fetch', p])
    rep = json.load(open(os.path.join(root, 'store', 'session_extend_report.json'), encoding='utf8'))
    why = str((rep.get('excluded') or {}).get('TSTA') or '')
    check(bars_of(root) == before, 'extend: a fetch taken at %s writes no bar, even with a settled scan' % FETCH_PRE)
    check(FETCH_PRE in why and '15:30' in why, 'extend: the exclusion names the fetch time and the settlement')
    shutil.rmtree(root, ignore_errors=True)


def case_extend_fetch_refuses_no_time():
    root = tree(built=POST)
    before = bars_of(root)
    p = fetch_file(root, fetched_at=None)
    rc, out = run([S, SESSION, '--root', root, '--fetch', p])
    rep = json.load(open(os.path.join(root, 'store', 'session_extend_report.json'), encoding='utf8'))
    why = str((rep.get('excluded') or {}).get('TSTA') or '')
    check(bars_of(root) == before, 'extend: a fetch that records no time writes no bar')
    check('records no time' in why, 'extend: the exclusion says the fetch records no time')
    shutil.rmtree(root, ignore_errors=True)


def case_extend_uses_a_per_code_time():
    root = tree(built=POST)
    # the run's own fetched_at is late, this code's bar was taken early: the per-code time is the one that decides
    p = fetch_file(root, fetched_at=FETCH_POST, times={'TSTA': FETCH_PRE})
    before = bars_of(root)
    rc, out = run([S, SESSION, '--root', root, '--fetch', p])
    check(bars_of(root) == before, 'extend: the per-code time wins over the run time, so an early bar is refused')
    shutil.rmtree(root, ignore_errors=True)


def case_repair_refuses_pre_settlement():
    root = tree(built=PRE, market_ahead=True)   # the scan is early too: the repair must not care about the scan, only the fetch
    before = bars_of(root)
    p = fetch_file(root, fetched_at=FETCH_PRE)
    rc, out = run([S, SESSION, '--root', root, '--repair', '--codes', 'TSTA', '--fetch', p])
    check(bars_of(root) == before, 'repair: a fetch taken at %s fills no hole (the scan is early as well)' % FETCH_PRE)
    check('not_settled' in out, 'repair: the code is blocked with not_settled and the reason')
    shutil.rmtree(root, ignore_errors=True)


def case_repair_writes_post_settlement():
    root = tree(built=PRE, market_ahead=True)
    p = fetch_file(root, fetched_at=FETCH_POST)
    rc, out = run([S, SESSION, '--root', root, '--repair', '--codes', 'TSTA', '--fetch', p])
    f = store(root)
    check(f['as_of'] == SESSION, 'repair: a fetch taken at %s fills the hole' % FETCH_POST)
    check(f['segments'][-1]['fetched_at'] == FETCH_POST, 'repair: the repaired bar is stamped with the fetch time')
    check(f['segments'][-1]['volume_final'] is True, 'repair: volume_final is recomputed for the bar it landed')
    check('2026-12-24' in (f.get('backfilled') or []), 'repair: the bar is recorded as backfilled')
    shutil.rmtree(root, ignore_errors=True)


def case_repair_allows_only_a_recorded_move():
    # A GUARD THAT CANNOT BE SATISFIED IS AN OFF SWITCH (main, 25 December 2026). A move over 12 per cent is refused unless a
    # person has written the allowance down with its evidence, and when it is allowed the store records which move, who
    # allowed it and on what, beside the bar - so a bar that crossed the guard never reads like one that did not.
    root = tree(built=POST, market_ahead=True)
    p = fetch_file(root, fetched_at=FETCH_POST, close=10.2 * 1.148)
    rc, out = run([S, SESSION, '--root', root, '--repair', '--codes', 'TSTA', '--fetch', p])
    check(store(root)['as_of'] == '2026-12-23' and 'move_' in out, 'repair: a 14.8% move is refused while no allowance is recorded')
    json.dump({'rows': {'TSTA': {SESSION: {'move_pct': 14.8, 'volume_ratio': 6.2, 'evidence': 'six times the volume',
                                          'approved': 'test'}}}},
              open(os.path.join(root, 'fairvalue', 'move_allowances.json'), 'w', encoding='utf8'))
    rc, out = run([S, SESSION, '--root', root, '--repair', '--codes', 'TSTA', '--fetch', p])
    f = store(root)
    check(f['as_of'] == SESSION, 'repair: the same bar lands once the move is allowed in writing')
    am = (f.get('allowed_moves') or [{}])[0]
    check(am.get('session') == SESSION and am.get('approved') == 'test' and 'volume' in str(am.get('evidence')),
          'repair: the allowance is recorded beside the bar, with who allowed it and the evidence')
    shutil.rmtree(root, ignore_errors=True)


def case_restater_refuses_pre_settlement():
    ca = {'ex_date': '2026-12-24', 'factor': 1.25}
    root = tree(seg_fetched='2026-12-23T15:10:00+02:00', ca=ca)
    before = store_bytes(root)
    rc, out = run([RESTATE, root, '--write'])
    check(store_bytes(root) == before, 'restater: a bar recorded at 15:10 on its own session is not restated')
    check('REFUSED' in out and '15:30' in out, 'restater: the refusal prints which bar, which time and why')
    shutil.rmtree(root, ignore_errors=True)


def case_restater_restates_settled():
    ca = {'ex_date': '2026-12-24', 'factor': 1.25}
    root = tree(seg_fetched='2026-12-23T16:00:00+02:00', ca=ca)
    rc, out = run([RESTATE, root, '--write'])
    f = store(root)
    check(f['bars'][0][4] == 8.0, 'restater: a bar recorded after its settlement is carried into post-action units (10.0/1.25)')
    check((f.get('restated_for') or {}).get('2026-12-24', {}).get('bars') == 3, 'restater: the store records what was restated')
    shutil.rmtree(root, ignore_errors=True)


def _series(last='2027-06-30', n=60):
    import datetime
    d = datetime.date.fromisoformat(last)
    return [{'date': (d - datetime.timedelta(days=n - 1 - i)).isoformat(), 'open': 10.0, 'high': 10.2,
             'low': 9.9, 'close': 10.1, 'volume': 1000} for i in range(n)]


def case_created_series_is_labelled():
    # A code the manifest records as status none has no series, and the extend's creation path is how it gets one. That
    # path cannot refuse - a series that is never created never exists - so the bar is stored and the FLAG says what it
    # is. Asserted rather than assumed, because a label nobody asserts is a label that drifts. (main, 25 December 2026)
    root = tree(built=POST)
    mp = os.path.join(root, 'store', 'manifest.json')
    man = json.load(open(mp, encoding='utf8'))
    man['rows'].append({'code': 'TSTN', 'status': 'none'})
    open(mp, 'w', encoding='utf8').write(dump(man))
    p = os.path.join(root, 'fetch_none.json')
    open(p, 'w', encoding='utf8').write(dump({'rows': {'TSTN': _series('2027-06-30')}, 'fetched_at': FETCH_POST}))
    rc, out = run([S, SESSION, '--root', root, '--backfill', '--codes', 'TSTN', '--fetch', p])
    fp = os.path.join(root, 'store', 'TSTN.json')
    check(os.path.exists(fp), 'creation: a status-none code gets a series from the fetch')
    f = json.load(open(fp, encoding='utf8'))
    seg = f['segments'][-1]
    check(len(f['bars']) >= 60, 'creation: the series clears the 60-bar store floor')
    check(seg['volume_final'] is is_final(seg['fetched_at'], f['bars'][-1][0]),
          'creation: volume_final agrees with the file\'s own recorded time and its own last bar')
    # the fixture's last bar is dated after the fetch on purpose, so the false branch is decided by the arithmetic and
    # not by what time the suite happens to run at
    check(seg['volume_final'] is False, 'creation: a bar dated after the fetch is stored NOT final on the first write')
    shutil.rmtree(root, ignore_errors=True)


def case_live_file_marks_its_capture():
    # THE SIXTH WRITER (main, 25 December 2026). live_prices.json was outside the rule: its 24 December capture at 14:43
    # left 23 of 224 rows between 1.5 and 5.2 per cent from the settled close and the app printed them as the session's
    # price. The rows stay - in session they are the only price there is - and the file says which kind of capture it is.
    import glob
    import datetime
    codes = {os.path.basename(q)[:-5] for q in glob.glob(os.path.join(REPO, 'idx', '*.json'))}
    codes |= {os.path.basename(q)[:-5] for q in glob.glob(os.path.join(REPO, 'studies_rest', 'studies_rest', 'pb', '*.json'))}
    rows = {}
    for c in sorted(codes):
        if not c.isupper():
            continue
        close = None
        for q in (os.path.join(REPO, 'idx', '%s.json' % c), os.path.join(REPO, 'store', '%s.json' % c)):
            try:
                b = json.load(open(q, encoding='utf8')).get('bars') or []
                if b:
                    close = b[-1][4]
                    break
            except Exception:
                pass
        if close:
            rows[c] = close

    def live(now, out):
        ut = int(datetime.datetime.fromisoformat(now).timestamp())
        scan = os.path.join(root, 'scan.json')
        open(scan, 'w', encoding='utf8').write(dump({'rows': {c: [p, 0.0, 5000, 'delayed_streaming_900', ut] for c, p in rows.items()}}))
        env = dict(os.environ, FAKE_NOW=now, LIVE_SCAN_FILE=scan, LIVE_OUT=out)
        return subprocess.run([sys.executable, os.path.join(HERE, 'live_prices.py')], cwd=REPO, capture_output=True, text=True, env=env)

    root = tempfile.mkdtemp(prefix='live-')
    pre, post, early = (os.path.join(root, n) for n in ('pre.json', 'post.json', 'early.json'))
    r1 = live('2026-12-24T14:43:00+02:00', pre)
    f1 = json.load(open(pre, encoding='utf8')) if os.path.exists(pre) else {}
    check(f1.get('settled') is False, 'live file: a 14:43 capture is marked NOT settled')
    check(f1.get('prices') and all(r.get('pre_settlement') is True for r in f1['prices'].values()),
          'live file: every row of a pre-settlement capture says so, and no row is dropped')
    check(f1.get('settlement_rule') == '15:30 Cairo (final_close_rule.py)', 'live file: the rule that judged it is named in the file')
    r2 = live('2026-12-24T15:50:00+02:00', post)
    f2 = json.load(open(post, encoding='utf8')) if os.path.exists(post) else {}
    check(f2.get('settled') is True, 'live file: the 15:50 settle round is marked settled')
    check(not any(r.get('pre_settlement') for r in (f2.get('prices') or {}).values()),
          'live file: a settled capture carries no pre-settlement mark')
    r3 = live('2026-12-24T15:10:00+02:00', early)
    check(not os.path.exists(early) and 'outside the session' in (r3.stdout + r3.stderr),
          'live file: a capture after the close but before the settlement is refused, not written')
    shutil.rmtree(root, ignore_errors=True)


def case_held_five_refuses():
    root = tree()
    rc, out = run([HELD_FIVE, '--root', root])
    check(rc == 2, 'held_five: no --fetched time is refused (exit 2)')
    check('REFUSED' in out, 'held_five: the refusal says so')
    rc2, out2 = run([HELD_FIVE, '--root', root, '--fetched', '2026-12-02T11:00:00+02:00'])
    check(rc2 == 3, 'held_five: a --fetched before the settlement of the last session it would append is refused (exit 3)')
    check('15:30' in out2, 'held_five: the refusal names the settlement')
    shutil.rmtree(root, ignore_errors=True)


def main():
    for fn in (case_extend_scan_refuses, case_extend_scan_writes, case_extend_fetch_uses_the_fetch_clock,
               case_extend_fetch_refuses_pre_settlement, case_extend_fetch_refuses_no_time,
               case_extend_uses_a_per_code_time, case_repair_refuses_pre_settlement,
               case_repair_writes_post_settlement, case_repair_allows_only_a_recorded_move, case_restater_refuses_pre_settlement,
               case_restater_restates_settled, case_created_series_is_labelled, case_live_file_marks_its_capture,
               case_held_five_refuses):
        fn()
    print('settlement rule: %d assertions, 6 writers asserted (extend scan path, extend fetch path, repair, restater, '
          'live_prices.json, held_five_segment)' % N)
    print('asserted on store/CODE.json and on the live file\'s own fields only: these trees have no node_modules, so no '
          'store/index.json was rebuilt and this run is not a build')
    return 0


if __name__ == '__main__':
    sys.exit(main())
