#!/usr/bin/env python3
"""Tests for scripts/backfill_behind.py: the per-code verdict before anything is appended.

The rule it exists for (main, 25 December 2026): a code whose gap begins at a session with a distribution disclosure
STOPS and is named, because a bar written in pre-distribution units beside post-distribution ones is worse than a missing
bar and nothing downstream can see it. EASB is the case that proved it: its gap begins at the 1-for-4 ex-date.
"""
import json, os, subprocess, sys, tempfile

bad = 0
def t(name, ok, x=None):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' ' + str(x)))
    if not ok: bad += 1

d = tempfile.mkdtemp(); out = os.path.join(d, 'b.json')
p = subprocess.run([sys.executable, 'scripts/backfill_behind.py', '2026-12-24', '--no-network', '--json', out],
                   capture_output=True, text=True)
t('B1 the classifier runs and writes its record', p.returncode == 0 and os.path.exists(out), (p.returncode, p.stderr[-300:]))
recs = json.load(open(out))['codes'] if os.path.exists(out) else []
# B2 DOES NOT REQUIRE A CODE TO BE BEHIND: an empty set is the state this check exists to reach, and a test that fails
# when the defect is fixed teaches the next person to loosen it. The property is that every entry is a code behind the
# session with a positive gap, and that the report still states what it protects when it names none.
t('B2 every entry is a code behind the session with a positive gap, and an empty set is a pass, not a failure',
  all(r['gap_sessions'] > 0 and r['store_ends'] < '2026-12-24' for r in recs) and 'PROPERTY:' in p.stdout, recs[:2])
# B3 IS A FIXTURE, NOT A LIVE CASE (28 December 2026). It read EASB, whose gap began at a recorded 1-for-4 ex-date -
# and EASB was healed on 27 December, so the assertion started failing because the code it named had stopped being behind.
# A test that fails when the defect it guards is fixed teaches the next person to loosen the test. The rule is the
# property: a gap that BEGINS at a recorded corporate action stops the code and names the factor.
_fx = tempfile.mkdtemp(); os.makedirs(os.path.join(_fx, 'store')); os.makedirs(os.path.join(_fx, 'fairvalue'))
json.dump({'dates': []}, open(os.path.join(_fx, 'egx_holidays.json'), 'w'))
json.dump({'rows': [{'code': 'TSTB', 'status': 'normal', 'as_of': '2026-12-16'}]}, open(os.path.join(_fx, 'store', 'manifest.json'), 'w'))
json.dump({'bars': [['2026-12-15', 10.0, 10.0, 10.0, 10.0, 1], ['2026-12-16', 10.0, 10.0, 10.0, 10.0, 1]]},
          open(os.path.join(_fx, 'store', 'TSTB.json'), 'w'))
json.dump({'rows': {'TSTB': {'ex_date': '2026-12-17', 'factor': 1.25}}}, open(os.path.join(_fx, 'fairvalue', 'corporate_actions.json'), 'w'))
_fxout = os.path.join(_fx, 'b.json')
p3 = subprocess.run([sys.executable, 'scripts/backfill_behind.py', '2026-12-24', '--root', _fx, '--no-network', '--json', _fxout],
                    capture_output=True, text=True)
_fxrecs = json.load(open(_fxout))['codes'] if os.path.exists(_fxout) else []
_fxb = [r for r in _fxrecs if r['code'] == 'TSTB']
t('B3 a gap that begins at a recorded corporate action stops the code and names the factor',
  _fxb and _fxb[0]['verdict'] == 'stop' and 'adjustment_recorded_on_2026-12-17' in _fxb[0]['why'] and '1.25' in _fxb[0]['why'],
  (_fxb, p3.stderr[-300:]))
t('B3b the report states the property it protects in words, on its first line',
  bool(p3.stdout.splitlines()) and p3.stdout.splitlines()[0].startswith('PROPERTY:') and '2026-12-24' in p3.stdout.splitlines()[0],
  p3.stdout.splitlines()[:1])
# B11: the --fetch document is honoured. On 28 December the units-change test could never fire from the CLI: main() loaded
# the fetch document and then reset it to {} four lines later, so MPRC and RUBX came back WALK when their series are in
# different units from the source. A test that only calls units_change() by hand cannot see that.
_fx2 = tempfile.mkdtemp(); os.makedirs(os.path.join(_fx2, 'store')); os.makedirs(os.path.join(_fx2, 'fairvalue'))
json.dump({'dates': []}, open(os.path.join(_fx2, 'egx_holidays.json'), 'w'))
json.dump({'rows': [{'code': 'TSTC', 'status': 'normal', 'as_of': '2026-12-16'}]}, open(os.path.join(_fx2, 'store', 'manifest.json'), 'w'))
_days = ['2026-12-%02d' % d for d in (10, 13, 14, 15, 16)]
json.dump({'bars': [[d, 10.0, 10.0, 10.0, 10.0, 1] for d in _days]}, open(os.path.join(_fx2, 'store', 'TSTC.json'), 'w'))
_fetch = os.path.join(_fx2, 'fetch.json')
json.dump({'rows': {'TSTC': [{'date': d, 'close': 6.36} for d in _days]}}, open(_fetch, 'w'))
_fx2out = os.path.join(_fx2, 'b.json')
subprocess.run([sys.executable, 'scripts/backfill_behind.py', '2026-12-24', '--root', _fx2, '--no-network', '--fetch', _fetch, '--json', _fx2out],
               capture_output=True, text=True)
_r2 = [r for r in (json.load(open(_fx2out))['codes'] if os.path.exists(_fx2out) else []) if r['code'] == 'TSTC']
t('B11 the CLI honours --fetch: a series on one ratio to the source is named a units change, not a move to reconcile',
  _r2 and _r2[0]['verdict'] == 'stop' and 'units_change_x0.6360' in _r2[0]['why'], _r2)
t('B4 no walkable code asks for more bars than the source will give, and no gap over the bound is walked',
  all(r['fetch_bars'] <= 200 for r in recs) and all(r['verdict'] != 'walk' for r in recs if r['gap_sessions'] > 60), [r['fetch_bars'] for r in recs])
t('B5 the walk verdicts carry no reason (a stop always does)', all((r['why'] == '') == (r['verdict'] == 'walk') for r in recs), [r for r in recs if r['why'] and r['verdict'] == 'walk'])
# 25 December 2026: a constant ratio across the shared dates is a units change, not a move, and the classifier must say so
# by arithmetic before a person is sent to look at a "move" that never happened. RUBX and MPRC are the two live cases.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import backfill_behind as BB
_store = tempfile.mkdtemp(); os.makedirs(os.path.join(_store, 'store'))
_days = ['2026-12-%02d' % d for d in (10, 13, 14, 15, 16, 17, 20, 21, 22, 23)]
_closes = [12.14, 12.24, 12.14, 13.03, 13.55, 13.10, 12.80, 13.20, 13.40, 13.55]
json.dump({'bars': [[d, c, c, c, c, 1] for d, c in zip(_days, _closes)]}, open(os.path.join(_store, 'store', 'TSTA.json'), 'w'))
_flat = [{'date': d, 'close': c * 0.636} for d, c in zip(_days, _closes)]
_moved = [{'date': d, 'close': c * (1 + (i - 5) * 0.02)} for i, (d, c) in enumerate(zip(_days, _closes))]
_one_bad = [dict(x) for x in _flat]; _one_bad[3] = {'date': _days[3], 'close': _closes[3] * 0.75}
t('B6 a constant ratio across every shared date is reported as a units change, with the factor',
  abs((BB.units_change(_store, 'TSTA', _flat) or 0) - 0.636) < 1e-9, BB.units_change(_store, 'TSTA', _flat))
t('B7 a series that moves is not called a units change, and too few shared dates is not evidence',
  BB.units_change(_store, 'TSTA', _moved) is None and BB.units_change(_store, 'TSTA', _flat[:3]) is None,
  (BB.units_change(_store, 'TSTA', _moved), BB.units_change(_store, 'TSTA', _flat[:3])))
t('B8 one bad print inside a re-based series does not hide it (MPRC: 39 of 40 dates on one ratio)',
  abs((BB.units_change(_store, 'TSTA', _one_bad) or 0) - 0.636) < 1e-9, BB.units_change(_store, 'TSTA', _one_bad))
# 25 December 2026: a session both sources were asked for and neither holds is a NAMED HOLE, and the classifier stops the
# code there instead of walking it toward a bar that does not exist. The count lives in fairvalue/source_holes.json.
holes = json.load(open('fairvalue/source_holes.json'))['rows'] if os.path.exists('fairvalue/source_holes.json') else []
_by = {h['code']: h['session'] for h in holes}
t('B9 every recorded hole is named with a date and the sources that were asked', len(holes) >= 1 and all(h.get('session') and h.get('checked') for h in holes), holes[:1])
_hit = [r for r in recs if _by.get(r['code'])]
t('B10 a recorded hole stops the code with the session named, and is not walked',
  bool(_hit) and all(r['verdict'] == 'stop' and r['why'] == 'no_source_holds_' + _by[r['code']] for r in _hit), [(r['code'], r['why']) for r in _hit])
print('ALL PASS' if bad == 0 else 'FAILED %d' % bad)
sys.exit(1 if bad else 0)
