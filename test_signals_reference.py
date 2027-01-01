#!/usr/bin/env python3
"""test_signals_reference.py: the base rate the card prints is the one the script computes, not a number typed once.

Three assertions, each one a way this could go wrong:
  1. fairvalue/signals_reference.json matches a fresh run of scripts/signals_base_rate.py (a hand-edited constant fails).
  2. the sample is a sample - rows and codes are large enough for the sentence to mean anything.
  3. the window is the store's, not the index history's: from is later than the index history's first session, which is
     the fact the card's own caveat depends on.

Run: python3 test_signals_reference.py
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
fails = 0


def report(ok, name, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


p = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'signals_base_rate.py'), '--check'],
                   capture_output=True, text=True, timeout=300, cwd=ROOT)
report(p.returncode == 0, 'the committed reference matches a fresh computation', (p.stdout + p.stderr)[:300])

ref = json.load(open(os.path.join(ROOT, 'fairvalue', 'signals_reference.json'), encoding='utf-8'))
report(ref.get('rows', 0) > 10000 and ref.get('codes', 0) > 100,
       'the sample is a sample: rows and codes', json.dumps({k: ref.get(k) for k in ('rows', 'codes')}))
report(isinstance(ref.get('rate_pct'), (int, float)) and 0 < ref['rate_pct'] < 100,
       'the rate is a percentage', str(ref.get('rate_pct')))

hist = json.load(open(os.path.join(ROOT, 'egx30_history.json'), encoding='utf-8'))['closes']
report(ref.get('from', '') > min(hist), 'the window starts after the index history does, which is what the caveat says',
       '%r vs %r' % (ref.get('from'), min(hist)))

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
