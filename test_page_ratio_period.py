#!/usr/bin/env python3
"""test_page_ratio_period.py: a multiple whose base is a different period names that period, or does not print.

THE FAULT THIS EXISTS FOR (31 December 2026). TAQA's assumption sentence printed «ربح السنة ... من غير فروق العملة
(0.0492 جنيه للسهم) ... حوالي 279 مرة ربح السنة المحسوب» beside a card printing 12.1x. Neither number is wrong: 0.0492 x
1,352,353,800 = 66.5m is the NINE-MONTH profit the page itself reports as 65.4m, and the card's 1.115 is twelve months
attributable. The sentence called nine months a year. SUGR is the other instance and worse: its 0.49 gives 69.7m, which
matches nothing on its own page - not the nine-month 185.2m, not the card's run-rate base, not the statement's 160.1m -
so neither the base nor its period can be derived.

WHAT IS PINNED: scripts/page_ratio_rule.py's period_findings() classifies each such sentence as RELABEL (the base
reproduces from the page's own nine-month profit within 10%, so the period is known and the word must change) or DROP
(the base does not reproduce, so the multiple must not print). It reports and does not rewrite: the replacement text is
Arabic prose and a wrong word on a served page is worse than a named defect.

The census that sized this: 121 assumption sentences carry a multiple, 77 of them earnings multiples, 74 already name a
period, and exactly 2 are in this shape.

Usage: python3 test_page_ratio_period.py [--script scripts/page_ratio_rule.py]
       --script runs the same cases against another copy, which is how the control is taken: pointed at the tree before
       this change, it fails because period_findings does not exist there.
"""
import argparse
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def load(path):
    spec = importlib.util.spec_from_file_location('prr_under_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def page(code):
    p = os.path.join(HERE, 'studies_rest', 'studies_rest', 'pages', code + '.json')
    return json.load(open(p, encoding='utf-8'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--script', default=os.path.join(HERE, 'scripts', 'page_ratio_rule.py'))
    a = ap.parse_args()
    m = load(a.script)
    check('the rule exposes period_findings', hasattr(m, 'period_findings'))
    if not hasattr(m, 'period_findings'):
        print('\n%d failure(s)' % len(FAILS))
        return 1

    taqa = m.period_findings(page('TAQA'), 'TAQA')
    rel = [x for x in taqa if x['kind'] == 'relabel']
    drp = [x for x in taqa if x['kind'] == 'drop']
    check('TAQA: both sentences are relabelled, none dropped', len(rel) == 2 and not drp, '%d relabel, %d drop' % (len(rel), len(drp)))
    check('TAQA: the implied base reproduces the page\'s nine-month profit',
          bool(rel) and abs(rel[0]['implied_m'] - rel[0]['page_nine_month_m']) < 2.0,
          str([(x['implied_m'], x['page_nine_month_m']) for x in rel]))
    check('TAQA: the proposed sentence says nine months and not the year',
          bool(rel) and '9 شهور' in rel[0]['proposed'] and 'ربح السنة' not in rel[0]['proposed'],
          (rel[0]['proposed'] if rel else '')[:120])

    sugr = m.period_findings(page('SUGR'), 'SUGR')
    srel = [x for x in sugr if x['kind'] == 'relabel']
    sdrp = [x for x in sugr if x['kind'] == 'drop']
    check('SUGR: nothing is relabelled, because its base reproduces nothing', not srel and len(sdrp) >= 1,
          '%d relabel, %d drop' % (len(srel), len(sdrp)))
    check('SUGR: the implied base does not match the page\'s nine-month profit',
          bool(sdrp) and abs(sdrp[0]['implied_m'] - sdrp[0]['page_nine_month_m']) > 10.0,
          str([(x['implied_m'], x['page_nine_month_m']) for x in sdrp][:2]))

    comi = m.period_findings(page('COMI'), 'COMI')
    check('COMI: a page whose sentences name their period produces no finding', not comi, str(comi)[:120])

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
