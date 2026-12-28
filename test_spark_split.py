#!/usr/bin/env python3
"""Tests for the time split in scripts/spark_threshold_test.py.

The property: a threshold is chosen on the first half and reported on the second, and every figure the second half prints
comes from sessions on the second half's side of the cut. The test that matters is not that the script runs - it is that
a version which reports the FITTED half fails, because a split that can quietly report the half it was tuned on is worse
than no split: it would look like a held-out result.
"""
import json, os, re, subprocess, sys, tempfile

bad = 0
def t(name, ok, x=None):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' ' + str(x)))
    if not ok: bad += 1

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(ROOT, 'scripts', 'spark_threshold_test.py')

def run(script=SCRIPT, root=ROOT, extra=()):
    out = os.path.join(tempfile.mkdtemp(), 'r.json')
    p = subprocess.run([sys.executable, script, root, '--json', out] + list(extra), capture_output=True, text=True)
    rec = json.load(open(out)) if os.path.exists(out) else None
    return p, rec

# S1: on the real tree, every date the second half's figures came from is after the cut, and the cut is a real session.
p, rec = run()
t('S1 the split runs and writes its record', p.returncode == 0 and rec and rec.get('cut'), (p.returncode, p.stderr[-300:]))
dates = [d for r in (rec or {}).get('rules', {}).values() for d in r.get('second_dates') or []]
t('S2 not one second-half figure comes from a session on or before the cut',
  bool(dates) and all(d > rec['cut'] for d in dates), ((rec or {}).get('cut'), dates[:3]))

# S3: a window that would run past the cut is not counted in that half - it is counted as cut out instead.
cut_out = sum((rec['rules'][k]['second'].get('cut_out') or 0) for k in rec['rules'])
t('S3 fires whose outcome window crosses the cut are counted as cut out, not as results',
  cut_out > 0, cut_out)

# S4: the baseline is per half, because a rising second half lifts every rate in it.
b1, b2 = rec['baseline']['first']['rate'], rec['baseline']['second']['rate']
t('S4 each half carries its own baseline, and the two are reported separately',
  isinstance(b1, (int, float)) and isinstance(b2, (int, float)) and 'first' in rec['baseline'] and 'second' in rec['baseline'], (b1, b2))

# S5: the report says how many independent windows each half carries, rather than quoting overlapping ones.
t('S5 every rule reports independent windows as resolved/WIN, not the overlapping observation count',
  all(r['independent_windows'] == r['second']['resolved'] // rec['win'] for r in rec['rules'].values()),
  [(k, r['independent_windows'], r['second']['resolved']) for k, r in rec['rules'].items()])

# S6: THE MUTANT. A copy that reports the fitted half must fail the property in S2.
mut = os.path.join(tempfile.mkdtemp(), 'mutant.py')
src = open(SCRIPT, encoding='utf-8').read()
assert "def half_of(date):" in src
# THE MUTANT SWAPS THE HALVES, which is what "reports the fitted half" looks like from outside: the numbers labelled
# second-half are the first half's. A mutant that simply reported nothing would be caught by S1, not by this property.
open(mut, 'w', encoding='utf-8').write(src.replace("    return 'first' if date <= CUT else 'second'",
                                                   "    return 'second' if date <= CUT else 'first'   # MUTANT: the halves are swapped"))
pm, recm = run(script=mut)
mdates = [d for r in (recm or {}).get('rules', {}).values() for d in r.get('second_dates') or []]
t('S6 a mutant that reports the fitted half fails the same property, so the split is not decorative',
  bool(mdates) and any(d <= recm['cut'] for d in mdates), ((recm or {}).get('cut'), mdates[:3]))

# S7: A REGIME CHANGE IS FOLLOWED. Two synthetic halves: the first rewards a volume spike, the second punishes it. The
# second-half rate must be the second half's, which a script reporting the fitted half could not produce.
def synth():
    d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'store'))
    dates = []
    y, m, day = 2024, 1, 1
    import datetime as dt
    cur = dt.date(2024, 1, 1)
    while len(dates) < 400:
        if cur.weekday() not in (4, 5): dates.append(cur.isoformat())
        cur += dt.timedelta(days=1)
    for code in ('AAAA', 'BBBB'):
        bars, price = [], 10.0
        for i, dd in enumerate(dates):
            spike = (i % 10 == 0 and i > 21)
            if spike:
                price *= 1.10 if i < 200 else 0.90
            bars.append([dd, price, price, price, price, 5.0 if spike else 1.0])
        json.dump({'code': code, 'bars': bars}, open(os.path.join(d, 'store', code + '.json'), 'w'))
    return d

d = synth()
ps, recs = run(root=d)
vol = (recs or {}).get('rules', {}).get('volume', {})
t('S7 the second-half rate is the second half\'s: a rule that works in the first half and fails in the second reports a low second-half rate',
  vol and vol['first'][str(vol['chosen'])]['rate'] > 80 and vol['second']['rate'] < 20,
  (vol.get('chosen'), {k: v['rate'] for k, v in (vol.get('first') or {}).items()}, vol.get('second', {}).get('rate')))

print('bad=%d' % bad)
sys.exit(1 if bad else 0)
