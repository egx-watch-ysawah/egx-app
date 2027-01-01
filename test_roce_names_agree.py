#!/usr/bin/env python3
"""The card and the verdict writer must accept the same ROCE input names (1 January 2027).

The records carry the two numbers a ROCE is built from under two name sets: operating_profit + capital_employed on the
older records, numerator + base on the ones pod10 writes. On 1 January the card was taught both (CapitalReturns.tsx
lines 349-366) and the verdict writer still read one, so it refused 62 of 156 records with «the inputs are not on the
record» when they were on the record under the other name.

Two lists in two languages cannot share a helper without a module nobody wants at half past five, so they are checked
against each other instead: this suite reads the accepted names out of both files and fails when they disagree, which is
the only failure mode that matters - a name added to one and not the other.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
TSX = os.path.join(ROOT, 'ui2026/CapitalReturns.tsx')
PY_FILE = os.path.join(ROOT, 'scripts/verdict_gen.py')
NUM = {'operating_profit', 'numerator'}
DEN = {'capital_employed', 'base'}
fails = 0


def t(name, ok, detail=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + detail) if detail and not ok else ''))
    if not ok:
        fails += 1


def tsx_names(src):
    num = {n for n in NUM if re.search(r"\?\.%s\b" % n, src) or re.search(r"'%s'" % n, src) or re.search(r"\.%s\b" % n, src)}
    den = {n for n in DEN if re.search(r"\?\.%s\b" % n, src) or re.search(r"'%s'" % n, src) or re.search(r"\.%s\b" % n, src)}
    return num, den


def py_names(src):
    m = re.search(r"NUM_NAMES\s*=\s*\(([^)]*)\)", src)
    d = re.search(r"DEN_NAMES\s*=\s*\(([^)]*)\)", src)
    parse = lambda s: {x.strip().strip("'\"") for x in s.split(',') if x.strip()}
    return (parse(m.group(1)) if m else set()), (parse(d.group(1)) if d else set())


def main():
    tsx, py = open(TSX, encoding='utf-8').read(), open(PY_FILE, encoding='utf-8').read()
    tn, td = tsx_names(tsx)
    pn, pd = py_names(py)
    t('the card accepts both numerator names (%s)' % ' '.join(sorted(tn)), tn == NUM, ' '.join(sorted(tn)))
    t('the card accepts both denominator names (%s)' % ' '.join(sorted(td)), td == DEN, ' '.join(sorted(td)))
    t('the verdict writer accepts both numerator names (%s)' % ' '.join(sorted(pn)), pn == NUM, ' '.join(sorted(pn)))
    t('the verdict writer accepts both denominator names (%s)' % ' '.join(sorted(pd)), pd == DEN, ' '.join(sorted(pd)))
    t('the two lists are the same list', tn == pn and td == pd,
      'card %s/%s vs writer %s/%s' % (sorted(tn), sorted(td), sorted(pn), sorted(pd)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
