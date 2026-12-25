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
t('B2 every entry is a code behind the session, with a positive gap', bool(recs) and all(r['gap_sessions'] > 0 and r['store_ends'] < '2026-12-24' for r in recs), recs[:2])
easb = [r for r in recs if r['code'] == 'EASB']
t('B3 a gap that begins at a recorded corporate action stops the code and names the factor',
  easb and easb[0]['verdict'] == 'stop' and 'adjustment_recorded_on_2026-12-17' in easb[0]['why'] and '1.25' in easb[0]['why'], easb)
t('B4 no walkable code asks for more bars than the source will give, and no gap over the bound is walked',
  all(r['fetch_bars'] <= 200 for r in recs) and all(r['verdict'] != 'walk' for r in recs if r['gap_sessions'] > 60), [r['fetch_bars'] for r in recs])
t('B5 the walk verdicts carry no reason (a stop always does)', all((r['why'] == '') == (r['verdict'] == 'walk') for r in recs), [r for r in recs if r['why'] and r['verdict'] == 'walk'])
print('ALL PASS' if bad == 0 else 'FAILED %d' % bad)
sys.exit(1 if bad else 0)
