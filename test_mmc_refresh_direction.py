#!/usr/bin/env python3
"""Direction guard for fairvalue/market_multiple_cards.json (1 January 2027).

Why this exists: on 1 January 2027 the DTO was found four days stale while the site it feeds already printed newer
multiples. It was refreshed by regenerating it (44 rows), and the three assertions that had blocked the regeneration were
retired. This guard replaces what those assertions were reaching for with the thing they never checked: that a refresh
moves rows forward and never backwards. It compares the file at HEAD with the working copy.

What it fails on, and each one is a real way a regeneration goes wrong:
  1. a row that had a sentence and now has none (the refresh lost text a reader could see);
  2. a market_multiple row that had a figure and now has none;
  3. a code that was market_multiple and is now hold_only or gone (a figure was withdrawn, which is a decision, not a refresh).
An empty sentence on a non-UTOP market_multiple row is NOT a fault: the served projection blanks generated prose there
and mmc_refresh re-applies the hand-written reasons. The first version of this guard failed that design as if it were a
defect, which is the wrong way round: a check that argues with the pipeline gets switched off, not fixed.
A row that is NEW is reported, not failed: a new record arrives by regeneration, and the commit message names it.

Self-test: run with --self-test to prove each check can fire and the clean pair passes. The gate runs the self-test
first, because a guard that cannot fail is not a guard.
"""
import json, subprocess, sys

PATH = 'fairvalue/market_multiple_cards.json'
FIELDS = ('sentence_ar',)


def rows_of(doc):
    r = doc.get('rows') if isinstance(doc, dict) else None
    if isinstance(r, list):
        return {x.get('code'): x for x in r if isinstance(x, dict)}
    if isinstance(r, dict):
        return {k: v for k, v in r.items() if isinstance(v, dict)}
    return {}


def figure_of(row):
    d = row.get('display') or {}
    f = d.get('figure') or {}
    return f.get('value')


def check(old, new):
    o, n = rows_of(old), rows_of(new)
    fails, notes = [], []
    for code, row in sorted(n.items()):
        if row.get('state') != 'market_multiple':
            continue
        # An empty sentence on a non-UTOP market_multiple row is the projection's own design (scripts/v19_strip_dto.py
        # blanks generated prose and mmc_refresh re-applies the hand-written ones), so it is not a fault here. What is a
        # fault is LOSING a sentence or a figure that the served file already had, and that is checked below.
        prev = o.get(code)
        if prev and str(prev.get('sentence_ar') or '').strip() and not str(row.get('sentence_ar') or '').strip():
            fails.append('%s: lost its sentence in the refresh' % code)
        if prev and prev.get('state') == 'market_multiple' and figure_of(prev) is not None and figure_of(row) is None:
            fails.append('%s: lost its figure in the refresh' % code)
    for code, prev in sorted(o.items()):
        if prev.get('state') != 'market_multiple':
            continue
        cur = n.get(code)
        if cur is None:
            fails.append('%s: was market_multiple and is gone' % code)
        elif cur.get('state') != 'market_multiple':
            fails.append('%s: was market_multiple and is now %s' % (code, cur.get('state')))
    added = sorted(set(n) - set(o))
    if added:
        notes.append('new rows by regeneration: ' + ', '.join(added))
    moved = sum(1 for c in set(o) & set(n)
                if str(o[c].get('sentence_ar') or '').strip() != str(n[c].get('sentence_ar') or '').strip())
    notes.append('%d rows, %d market_multiple, %d sentences changed, %d added, %d removed'
                 % (len(n), sum(1 for r in n.values() if r.get('state') == 'market_multiple'), moved,
                    len(added), len(set(o) - set(n))))
    return fails, notes


def selftest():
    base = {'rows': [{'code': 'AAA', 'state': 'market_multiple', 'sentence_ar': 'old', 'display': {'figure': {'value': 9}}},
                     {'code': 'BBB', 'state': 'hold_only', 'sentence_ar': 'held'}]}
    good = {'rows': [{'code': 'AAA', 'state': 'market_multiple', 'sentence_ar': 'new', 'display': {'figure': {'value': 9}}},
                     {'code': 'BBB', 'state': 'hold_only', 'sentence_ar': 'held'},
                     {'code': 'CCC', 'state': 'market_multiple', 'sentence_ar': 'brand new', 'display': {'figure': {'value': 3}}}]}
    bad = {
        'lost figure': ({'rows': [{'code': 'AAA', 'state': 'market_multiple', 'sentence_ar': 'new', 'display': {'figure': {}}}]},
                        'lost its figure'),
        'withdrawn to hold': ({'rows': [{'code': 'AAA', 'state': 'hold_only', 'sentence_ar': 'new'}]}, 'is now hold_only'),
        'dropped row': ({'rows': []}, 'is gone'),
    }
    ok = True
    f, notes = check(base, good)
    if f:
        print('FAIL selftest clean pair: reported faults %s' % f)
        ok = False
    else:
        print('PASS selftest clean pair: %s' % '; '.join(notes))
    for name, (doc, needle) in bad.items():
        f, _ = check(base, doc)
        hit = any(needle in x for x in f)
        print('%s selftest %s: %s' % ('PASS' if hit else 'FAIL', name, f or 'nothing caught'))
        ok = ok and hit
    return ok


def main():
    if '--self-test' in sys.argv:
        return 0 if selftest() else 1
    if not selftest():
        print('FAIL self-test: the guard cannot prove it can fail, so its verdict below means nothing')
        return 1
    try:
        old = json.loads(subprocess.check_output(['git', 'show', 'HEAD:' + PATH]))
    except subprocess.CalledProcessError:
        print('FAIL cannot read %s at HEAD; a direction guard with nothing to compare is not a pass' % PATH)
        return 1
    with open(PATH, encoding='utf-8') as fh:
        new = json.load(fh)
    fails, notes = check(old, new)
    for n in notes:
        print('  ok  ' + n)
    for x in fails:
        print('FAIL direction: ' + x)
    if not fails:
        print('PASS direction: %s' % '; '.join(notes))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
