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
# signals: the shared bar layer includes the store, the ledger rewinds, the close check sees the spark tab
import importlib, live_common as LC, shutil
cwd0 = os.getcwd(); e = tempfile.mkdtemp(); os.makedirs(e + '/idx'); os.makedirs(e + '/store'); os.chdir(e)
json.dump({'bars': [['2026-11-25', 1, 1, 1, 1, 1], ['2026-11-26', 1, 1, 1, 2, 1]]}, open('idx/AAA.json', 'w')); json.dump({'bars': [['2026-11-26', 1, 1, 1, 3, 1], ['2026-12-01', 1, 1, 1, 4, 1]]}, open('store/AAA.json', 'w')); json.dump({'bars': [['2026-12-01', 1, 1, 1, 5, 1]]}, open('store/BBB.json', 'w')); json.dump({'rows': {}}, open('store/index.json', 'w'))
B = LC.bars_by_code()
t('L1 bars_by_code merges store into idx by date, the store wins on a shared date', [x[0] for x in B['AAA']] == ['2026-11-25', '2026-11-26', '2026-12-01'] and B['AAA'][1][4] == 3, B.get('AAA'))
t('L2 a store-only code is included, store/index.json is not read as a code', set(B) == {'AAA', 'BBB'}, sorted(B))
json.dump({'official_through': '2026-11-29', 'processed_through': '2026-11-29', 'entries': [{'id': 'a', 'fired_at': '2026-11-26'}, {'id': 'b', 'fired_at': '2026-11-29'}], 'held_back': {'x': 1}, 'partial_sessions': [1], 'tv_reconcile': [1]}, open('signals_live_ledger.json', 'w'))
r2 = subprocess.run([sys.executable, cwd0 + '/scripts/ledger_rewind.py', '2026-11-26', '--root', e], capture_output=True, text=True); LG = json.load(open('signals_live_ledger.json'))
t('L3 ledger_rewind keeps entries up to the date and clears the partial state', r2.returncode == 0 and LG['processed_through'] == '2026-11-26' and [x['id'] for x in LG['entries']] == ['a'] and 'held_back' not in LG and LG['partial_sessions'] == [] and LG['tv_reconcile'] == [], (r2.stdout, LG))
os.chdir(cwd0)
import close_build_check as CC
src = open('scripts/close_build_check.py').read()
t('L4 close check fails when the spark tab is not on the session (source check)', "signals_tab as_of_close" in src and "processed_through" in src and "held-back or partial" in src)
t('L5 close-build runs the index pass with INDEX_CLOSE_PASS and commits egx30_level.json', 'INDEX_CLOSE_PASS=1 python3 scripts/egx30_level.py' in open('.github/workflows/close-build.yml').read() and 'egx30_level.json' in open('.github/workflows/close-build.yml').read().split('Commit and push')[1])
t('L6 signals-gen also runs after flow-signal and close-build', all(x in open('.github/workflows/signals-gen.yml').read().split('workflow_run:')[1].split('schedule:')[0] for x in ('prelim-bar', 'flow-signal', 'close-build')))
# provenance, final volume, settle
import signals_gen as SG
e2 = tempfile.mkdtemp(); os.makedirs(e2 + '/store'); os.chdir(e2)
json.dump({'segments': [{'source': 'Starta Markets', 'from': '2025-01-01', 'to': '2026-11-26'}, {'source': 'TradingView', 'from': '2026-11-29', 'to': '2026-12-01', 'volume_final': True}]}, open('store/AAA.json', 'w'))
json.dump({'segments': [{'source': 'TradingView', 'from': '2026-11-29', 'to': '2026-12-01', 'volume_final': False}]}, open('store/BBB.json', 'w'))
t('P1 a fire on a Starta bar says Starta, confirmed, volume starta for volspike only', SG.bar_provenance('AAA', '2026-11-26', 'volspike', False) == {'source': 'Starta Markets', 'confirmed_by_starta': True, 'vol_basis': 'starta'} and SG.bar_provenance('AAA', '2026-11-26', 'breakout60', False)['vol_basis'] is None)
t('P2 a fire on a final TradingView bar says tv_final (volspike and locked combo), none for a close-only signal', SG.bar_provenance('AAA', '2026-12-01', 'volspike', False) == {'source': 'TradingView', 'confirmed_by_starta': False, 'vol_basis': 'tv_final'} and SG.bar_provenance('AAA', '2026-12-01', 'breakout60', True)['vol_basis'] == 'tv_final' and SG.bar_provenance('AAA', '2026-12-01', 'rsi30', False)['vol_basis'] is None)
t('P3 a non-final TradingView segment says tv_not_final', SG.bar_provenance('BBB', '2026-12-01', 'volspike', False)['vol_basis'] == 'tv_not_final')
t('P4 no store file: Starta', SG.bar_provenance('ZZZ', '2026-12-01', 'volspike', False)['source'] == 'Starta Markets')
ep = lambda h, m: int(datetime.datetime(2026, 12, 1, h, m, tzinfo=ZoneInfo('Africa/Cairo')).timestamp())
t('P5 scan row final only from 15:30 Cairo', SG.tv_row_final(ep(15, 30)) and SG.tv_row_final(ep(16, 36)) and not SG.tv_row_final(ep(15, 29)) and not SG.tv_row_final(ep(15, 20)))
json.dump({'session_date': '2026-12-01', 'settled': False, 'entries': [{'code': 'X'}], 'generated_at': 'old'}, open('signals_prelim.json', 'w')); json.dump({'session_date': '2026-12-01', 'as_of_close': '2026-11-30', 'stocks': [{'code': 'ORHD'}], 'generated_at': 'old'}, open('signals_votes_intraday.json', 'w'))
r3 = subprocess.run([sys.executable, cwd0 + '/scripts/intraday_settle.py', '2026-12-01'], capture_output=True, text=True); SP = json.load(open('signals_prelim.json')); SV = json.load(open('signals_votes_intraday.json'))
t('P6 intraday_settle empties both intraday files for the session and stamps the real time', r3.returncode == 0 and SP['settled'] is True and SP['entries'] == [] and SV['stocks'] == [] and SV['as_of_close'] == '2026-12-01' and SP['generated_at'] != 'old', (r3.stdout, SP, SV))
json.dump({'session_date': '2026-11-30', 'settled': False, 'entries': [1]}, open('signals_prelim.json', 'w'))
subprocess.run([sys.executable, cwd0 + '/scripts/intraday_settle.py', '2026-12-01'], capture_output=True, text=True)
t('P7 a file of another session is left alone', json.load(open('signals_prelim.json'))['entries'] == [1])
os.chdir(cwd0)
cb = open('.github/workflows/close-build.yml').read()
t('P8 close-build runs the settle step before the index step and commits both intraday files', 'intraday_settle.py' in cb and cb.index('intraday_settle.py') < cb.index('INDEX_CLOSE_PASS') and 'signals_prelim.json signals_votes_intraday.json' in cb.split('Commit and push')[1])
# fires on a price still قيد التأكيد: flagged, not counted, not called confirmed; counted again when the flag clears
e3 = tempfile.mkdtemp(); RJ = json.load(open('fairvalue/ranges.json')); flagged = [c for c, r in RJ['rows'].items() if r.get('price_unconfirmed') is True]
def run_sig(rj, out):
    os.makedirs(out, exist_ok=True); json.dump(rj, open(out + '/r.json', 'w'))
    env = dict(os.environ, FAKE_NOW='2026-12-01T19:40:00+02:00', SIG_OUT_DIR=out, SIG_RANGES=out + '/r.json')
    r = subprocess.run([sys.executable, 'scripts/signals_gen.py'], capture_output=True, text=True, env=env); return r.returncode, json.load(open(out + '/signals_live_ledger.json')), json.load(open(out + '/signals_tab.json'))
rc1, L1, T1 = run_sig(RJ, e3 + '/a'); fl1 = [x for x in L1['entries'] if x.get('price_unconfirmed')]
RJ2 = json.loads(json.dumps(RJ)); [RJ2['rows'][c].pop('price_unconfirmed', None) for c in flagged]
rc2, L2, T2 = run_sig(RJ2, e3 + '/b'); fl2 = [x for x in L2['entries'] if x.get('price_unconfirmed')]
t('U1 a fire on a flagged price carries price_unconfirmed', rc1 == 0 and {x['code'] for x in fl1} == {x['code'] for x in L1['entries'] if x['code'] in flagged and x['fired_at'] == '2026-12-01'} and len(fl1) >= 1, [(x['code'], x['signal']) for x in fl1])
t('U2 flagged fires are left out of every counter', L1['counters']['discovered_stocks'] == len({x['code'] for x in L1['entries'] if not x.get('price_unconfirmed')}) and sum(L1['counters'][k] for k in ('worked', 'failed', 'pending')) == len([x for x in L1['entries'] if not x.get('price_unconfirmed')]), L1['counters'])
tf = [s for s in T1['signals'] if s.get('price_unconfirmed')]
t('U3 their tab status_ar has قيد التأكيد and not مؤكدة', len(tf) == len(fl1) and all('قيد التأكيد' in s['status_ar'] and 'مؤكدة' not in s['status_ar'] for s in tf), [s['status_ar'] for s in tf])
t('U4 when the flag clears the same fires count and are called confirmed', rc2 == 0 and not fl2 and L2['counters']['discovered_stocks'] > L1['counters']['discovered_stocks'] and all('مؤكدة' in s['status_ar'] for s in T2['signals'] if s['code'] in {x['code'] for x in fl1}), (L1['counters'], L2['counters']))
hs = open('ui2026/HomeSignals.tsx', encoding='utf8').read()
t('U5 the Home cards: counts skip flagged fires, the price shows (قيد التأكيد)', "x.price_unconfirmed !== true) : []" in hs and "' (قيد التأكيد) '" in hs)
cb2 = open('.github/workflows/close-build.yml').read()
t('U6 close-build runs the signals step after unconfirmed_flags', cb2.index('unconfirmed_flags.py') < cb2.index('python3 scripts/signals_gen.py'))
eg = json.load(open('egx30_level.json'))
t('U7 egx30_level carries the times note and scanner_update_time (14:30 Cairo)', 'times_note' in eg and all(isinstance(v.get('scanner_update_time'), int) for v in eg['indices'].values()) and datetime.datetime.fromtimestamp(eg['indices']['EGX30']['scanner_update_time'], ZoneInfo('Africa/Cairo')).strftime('%H:%M') == '14:30', eg.get('times_note'))
# U8 the UI bundle must compile (esbuild); file-reading tests alone missed a comment that swallowed a function
import subprocess, os
_nm = os.path.exists('node_modules') or os.path.exists('/tmp/w/node_modules')
if _nm:
    _r = subprocess.run(['node', '-e', "const e=require('esbuild');for(const f of ['ui2026/HomeSignals.tsx','appbar.tsx','refresh.tsx','homeboard.tsx'])e.transformSync(require('fs').readFileSync(f,'utf8'),{loader:'tsx'})"], capture_output=True, text=True, env=dict(os.environ, NODE_PATH='/tmp/w/node_modules'))
    t('U8 HomeSignals.tsx and appbar.tsx compile (esbuild transform)', _r.returncode == 0, _r.stderr[:300])
    _src = open('ui2026/HomeSignals.tsx', encoding='utf8').read()
    t('U8b badge count (useSignalStocks) skips flagged fires', 'useSignalStocks = () => { const f = useLedger(); return new Set(rowsOf(f).filter(s => s.price_unconfirmed !== true)' in _src)
else:
    print('SKIP U8 (no node_modules)')

# U9 closed-market source line and spark count sentence (source checks; no browser render)
_rf = open('refresh.tsx', encoding='utf8').read(); _hs = open('ui2026/HomeSignals.tsx', encoding='utf8').read()
t('U9 refresh srcLine: no "newer snapshot to come" line when the market is closed and a close date or TradingView close is known', "sourceState.tv === 'stale' ? (!inSessionNow() && (tvc || closeDate || !afterCloseCairo(fileAt)) ? ''" in _rf)
t('U9b spark count sentence uses the unflagged rows (same rule as the counters)', "Object.keys(byc).length" in _hs and "crows.length" in _hs and "rows.filter(r => r.price_unconfirmed !== true)" in _hs)

# U10 portfolio page: closed-market base sentence names both dates; stale line silent unless the file is after the close
_hb = open('homeboard.tsx', encoding='utf8').read()
t('U10 portfolio sentence says change of today date compared with the base close date', "!inSessionNow() && dataIsToday() && lastBarAr() && refDateAr()) ? <>النسبة = تغيّر {lastBarAr()} مقارنة بإقفال {refDateAr()}" in _hb)

print('FAILED %d' % bad if bad else 'ALL PASS'); sys.exit(1 if bad else 0)
