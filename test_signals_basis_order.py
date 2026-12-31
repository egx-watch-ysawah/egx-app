#!/usr/bin/env python3
"""test_signals_basis_order.py: the sentence naming the two bases comes before the numbers, not after them.

On 31 December the الإشارات page listed fired signals and two score lists, and the one sentence that says which
basis each figure has - prices from today's delayed snapshot with its time and lag, the score computed on the shipped
close - was the last thing in the block. A reader met the numbers first and the explanation last (main, 31 December
2026: lift it, do not split the block).

Pinned: the basis paragraph precedes the first list heading, it is still one paragraph and still the same sentence
(nothing reworded), and it is not duplicated.
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def main():
    src = open(os.path.join(ROOT, 'ui2026', 'Signals.tsx'), encoding='utf-8').read()
    lines = src.split('\n')
    basis = [i for i, l in enumerate(lines) if 'LDs && d && d.nLive' in l]
    first_list = [i for i, l in enumerate(lines) if 'إشارات آخر إقفال' in l]
    strong = [i for i, l in enumerate(lines) if 'أقوى قراءة فنية' in l]
    check('the basis paragraph appears exactly once', len(basis) == 1, '%d occurrences' % len(basis))
    check('the fired list heading appears exactly once', len(first_list) == 1)
    if basis and first_list:
        check('the basis paragraph comes before the fired list', basis[0] < first_list[0],
              'basis line %d, heading line %d' % (basis[0] + 1, first_list[0] + 1))
    if basis and strong:
        check('and before the score lists it describes', basis[0] < strong[0])
    check('the sentence itself is unchanged',
          'السعر والتغيّر في القايمتين دول' in src and 'القراءة (النقاط) محسوبة على' in src)
    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
