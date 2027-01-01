#!/usr/bin/env python3
"""test_slim_class.py: the slim classifier says which difference it found, and says none when there is none.

The classifier decides whether a session keeps its derived file or loses it, and it lived in a heredoc inside the
close-build step until 1 January 2027 - nothing could run it except the whole workflow, so nothing could prove it. These
three cases are the proof: an identical pair is none, a numeric change is numeric, and a text-only change is wording. The
numeric case is the one that matters: a stale derived price must never reach the site, so a classifier that calls a
number a wording is the defect this file is here to catch.

Run: python3 test_slim_class.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(ROOT, 'scripts', 'slim_class.py')
SRC = os.path.join(ROOT, 'fairvalue', 'ranges_slim.json')
fails = 0


def report(ok, name, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' | ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


def classify(regen, committed):
    p = subprocess.run([sys.executable, SCRIPT, regen, committed], capture_output=True, text=True, timeout=120)
    return p.stdout.strip()


d = tempfile.mkdtemp(prefix='slimclass-')
try:
    committed = os.path.join(d, 'committed.json')
    regen = os.path.join(d, 'regen.json')
    shutil.copy(SRC, committed)
    shutil.copy(SRC, regen)
    report(classify(regen, committed) == 'none', 'an identical pair is none',
           classify(regen, committed))

    doc = json.load(open(regen, encoding='utf-8'))
    key = sorted(doc['rows'])[0]
    row = doc['rows'][key]
    if isinstance(row.get('range'), dict) and 'high' in row['range']:
        row['range']['high'] = float(row['range']['high']) + 1.0
    else:
        raise SystemExit('the slim row shape this test edits is gone: %r' % (row,))
    json.dump(doc, open(regen, 'w', encoding='utf-8'), ensure_ascii=False)
    report(classify(regen, committed) == 'numeric', 'a changed number is numeric, so the slim is held out of the commit',
           classify(regen, committed))

    shutil.copy(SRC, regen)
    doc = json.load(open(regen, encoding='utf-8'))
    changed = False
    for row in doc['rows'].values():
        if isinstance(row.get('confidence_ar'), str):
            row['confidence_ar'] = row['confidence_ar'] + ' (اختبار)'
            changed = True
            break
    if not changed:
        raise SystemExit('no row carries confidence_ar, so the wording case cannot be built')
    json.dump(doc, open(regen, 'w', encoding='utf-8'), ensure_ascii=False)
    report(classify(regen, committed) == 'wording', 'a changed sentence is wording, so the slim is carried',
           classify(regen, committed))
finally:
    shutil.rmtree(d, ignore_errors=True)

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
