#!/usr/bin/env python3
"""Offline tests for the after-close scripts: final-close rule, gate, flow session guard, close-build checks, merge. Run: python3 test_close_build.py"""
import datetime, json, os, subprocess, sys, tempfile
sys.path.insert(0, 'scripts')
from zoneinfo import ZoneInfo
import final_close_rule as F, close_build_gate as G
bad = 0
def t(name, ok, x=None):
    global bad; print(('PASS ' if ok else 'FAIL ') + name, '' if ok else repr(x)); bad += 0 if ok else 1
# final-close rule: 15:30 Cairo of the session date
t('R1 16:36 Cairo on the session date is final', F.is_final('2026-12-01T16:36:50+02:00', '2026-12-01'))
t('R2 15:29 Cairo is not final', not F.is_final('2026-12-01T15:29:59+02:00', '2026-12-01'))
t('R3 15:30 Cairo is final', F.is_final('2026-12-01T15:30:00+02:00', '2026-12-01'))
t('R4 a fetch made the day BEFORE the session is not final', not F.is_final('2026-11-30T18:00:00+02:00', '2026-12-01'))
t('R5 UTC time is converted (13:40Z = 15:40 Cairo winter)', F.is_final('2026-12-01T13:40:00+00:00', '2026-12-01') and not F.is_final('2026-12-01T13:20:00+00:00', '2026-12-01'))
t('R6 unreadable input is not final', not F.is_final(None, '2026-12-01') and not F.is_final('x', 'y'))
# gate
d = tempfile.mkdtemp(); os.makedirs(d + '/store')
def w(p, o): json.dump(o, open(d + '/' + p, 'w'))
w('egx_holidays.json', {'dates': ['2026-12-03']}); w('store/manifest.json', {'rows': [{'code': 'AAA', 'status': 'ok', 'as_of': '2026-11-30'}]})
w('tv_close_hist.json', {'days': {'2026-12-01': {'rows': {('C%d' % i): [1] for i in range(30)}}}})
now = lambda s: datetime.datetime.fromisoformat(s).replace(tzinfo=ZoneInfo('Africa/Cairo'))
t('G1 Tuesday 16:45 with the scan present runs', G.decide(d, now('2026-12-01T16:45:00')) == (True, '2026-12-01', 'ok'))
t('G2 16:39 waits', G.decide(d, now('2026-12-01T16:39:00'))[0] is False)
t('G3 Friday never runs', G.decide(d, now('2026-12-04T17:00:00'))[0] is False)
t('G4 a holiday never runs', G.decide(d, now('2026-12-03T17:00:00'))[0] is False)
w('store/manifest.json', {'rows': [{'code': 'AAA', 'status': 'ok', 'as_of': '2026-12-01'}]})
t('G5 store already has the day: no second run', G.decide(d, now('2026-12-01T18:05:00'))[0] is False)
w('store/manifest.json', {'rows': [{'code': 'AAA', 'status': 'ok', 'as_of': '2026-11-30'}]}); w('tv_close_hist.json', {'days': {}})
t('G6 scan not stored yet: waits for the retry', G.decide(d, now('2026-12-01T16:45:00'))[0] is False)
t('G7 21:00 or later: too late', G.decide(d, now('2026-12-01T21:00:00'))[0] is False)
# flow session guard
def guard(new, old):
    w('n.json', new); w('o.json', old); return subprocess.run([sys.executable, 'scripts/flow_session_guard.py', d + '/n.json', d + '/o.json'], capture_output=True, text=True).returncode
S = lambda sess, **st: {'session': sess, 'stocks': {k: {'date': v} for k, v in st.items()}}
t('S1 an older Starta session cannot overwrite a newer one', guard(S('2026-11-26', A='2026-11-26'), S('2026-12-01', A='2026-12-01')) == 1)
t('S2 one stock older than the committed file fails', guard(S('2026-12-01', A='2026-12-01', B='2026-11-26'), S('2026-12-01', A='2026-12-01', B='2026-12-01')) == 1)
t('S3 same session passes (Starta official replaces TradingView)', guard(S('2026-12-01', A='2026-12-01'), S('2026-12-01', A='2026-12-01')) == 0)
t('S4 a newer session passes', guard(S('2026-12-02', A='2026-12-02'), S('2026-12-01', A='2026-12-01')) == 0)
# history merge: only dates after the last row, twice = once
os.makedirs(d + '/h'); json.dump({'A': [{'date': '2026-11-26', 'close': 1}]}, open(d + '/h/chunk_0.json', 'w')); w('add.json', {'A': [{'date': '2026-11-26', 'close': 9}, {'date': '2026-11-29', 'close': 2}]})
for _ in range(2): subprocess.run([sys.executable, 'scripts/flow_hist_merge.py', d + '/h', d + '/add.json'], capture_output=True)
h = json.load(open(d + '/h/chunk_0.json'))['A']
t('M1 merge adds only the later date, never rewrites the old row, and is idempotent', [r['date'] for r in h] == ['2026-11-26', '2026-11-29'] and h[0]['close'] == 1, h)
# the live data: the real checks on the committed tree
r = subprocess.run([sys.executable, 'scripts/close_build_check.py', '2026-12-01'], capture_output=True, text=True)
t('C1 close_build_check passes on the committed 2026-12-01 build', r.returncode == 0, r.stdout[-400:])
print('FAILED %d' % bad if bad else 'ALL PASS'); sys.exit(1 if bad else 0)
