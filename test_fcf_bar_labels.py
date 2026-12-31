#!/usr/bin/env python3
"""test_fcf_bar_labels.py: the two limbs of the free-cash-flow bar say which is which.

The bar draws operating cash flow and capital spending end to end from zero and printed their figures under it with
nothing naming them - the record's fcf.ocf and fcf.capex, which on ADCI read 35,230,607 and -56,583,215 when this was
written and move with the record - so a reader who is not a specialist could not tell the
operating flow from the capex, which is the reason for drawing two limbs rather than one number (main, 31 December
2026).

Pinned: each segment's figure carries a label, the two labels are the words the bar's own caption already uses, and
the net is still the chip above the bar rather than a third number under it.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def main():
    src = open(os.path.join(ROOT, 'ui2026', 'CapitalReturns.tsx'), encoding='utf-8').read()
    i = src.index('function FcfBar')
    j = src.index('cr-zero-lab', i)
    bar = src[i:j]
    check('the operating segment is labelled', "'التشغيل'" in bar)
    check('the capital spending segment is labelled', "'الصرف الرأسمالي'" in bar)
    check('the label sits inside the same element as the figure',
          'cr-seg-lab' in bar and bar.index('cr-seg-lab') < bar.index('{num(p.raw)}'))
    check('the bar still draws two segments and a zero mark',
          "parts.push({ k: 'ocf'" in bar and "parts.push({ k: 'capex'" in bar and 'cr-zero' in bar)
    check('the net is not printed a third time under the bar', bar.count('{num(p.raw)}') == 1)
    check('the words are the ones the caption already uses',
          'التشغيل' in src and 'الصرف الرأسمالي' in src)
    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
