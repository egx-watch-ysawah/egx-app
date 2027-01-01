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


def classify(regen, committed, store_session=''):
    args = [sys.executable, SCRIPT, regen, committed] + ([store_session] if store_session else [])
    p = subprocess.run(args, capture_output=True, text=True, timeout=120)
    return p.stdout.strip()


def stamp(path, session):
    doc = json.load(open(path, encoding='utf-8'))
    doc['session'] = session
    json.dump(doc, open(path, 'w', encoding='utf-8'), ensure_ascii=False)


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

    # THE FOURTH VERDICT (main, 1 January 2027). A session advance carries the slim and stays green; every way of
    # reaching it that is not a session advance must not.
    shutil.copy(SRC, regen)
    shutil.copy(SRC, committed)
    doc = json.load(open(regen, encoding='utf-8'))
    doc['rows'][key]['range']['high'] = float(doc['rows'][key]['range']['high']) + 1.0
    json.dump(doc, open(regen, 'w', encoding='utf-8'), ensure_ascii=False)
    regen_session = json.load(open(regen, encoding='utf-8'))['session']
    stamp(committed, '2026-01-01')
    report(classify(regen, committed, regen_session) == 'session-advance',
           'a number that moved because the session moved is a session advance, not a defect',
           classify(regen, committed, regen_session))

    report(classify(regen, committed, '') == 'numeric',
           'the same pair with no store session is numeric: the fourth verdict cannot be claimed without the store',
           classify(regen, committed, ''))

    stamp(committed, regen_session)
    report(classify(regen, committed, regen_session) == 'numeric',
           'a file stamped for the SAME session that still disagrees is numeric - this is the case the fourth word must never swallow',
           classify(regen, committed, regen_session))

    stamp(committed, '2099-12-31')
    report(classify(regen, committed, regen_session) == 'numeric',
           'a file stamped AHEAD of the store is numeric: a slim cannot describe a session nobody has',
           classify(regen, committed, regen_session))

    stamp(committed, '2026-01-01')
    report(classify(regen, committed, '2026-06-30') == 'numeric',
           'a regeneration whose stamp is not the store session cannot grant it either',
           classify(regen, committed, '2026-06-30'))

    # A RESTAMP WITH IDENTICAL ROWS IS STILL A DIFFERENT FILE, and the word must be about the file.
    shutil.copy(SRC, regen)
    shutil.copy(SRC, committed)
    stamp(committed, '2026-01-01')
    report(classify(regen, committed, regen_session) == 'session-advance',
           'rows identical and the committed stamp earlier is still a session advance, not none',
           classify(regen, committed, regen_session))
    stamp(committed, '2099-12-31')
    report(classify(regen, committed, regen_session) == 'numeric',
           'rows identical and the committed stamp ahead is numeric, not none',
           classify(regen, committed, regen_session))
finally:
    shutil.rmtree(d, ignore_errors=True)

print('\n%d failure(s)' % fails)
sys.exit(1 if fails else 0)
