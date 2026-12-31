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

FROZEN FIXTURE, NOT THE LIVE PAGES (31 December 2026, after this test went red on main). The first version read
studies_rest/studies_rest/pages and pb as its input, and the day the pages were themselves rewritten - price moved
13.75 to 14.50 on TAQA, the 274x clause dropped out - every assertion of the form "the rule finds N findings here"
found zero and the test failed while the rule was fine. A test whose input is the thing the transform consumes stops
guarding the transform the moment the transform runs. So the input is a byte copy of the pages and cards as they stood
at 7ef4482, the tree before the rewrite, kept under testdata/pre_rewrite/. Nothing here reads the live tree.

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


FIXTURE = os.path.join(HERE, 'testdata', 'pre_rewrite')


def page(code):
    p = os.path.join(FIXTURE, 'pages', code + '.json')
    return json.load(open(p, encoding='utf-8'))


def card(code):
    p = os.path.join(FIXTURE, 'pb', code + '.json')
    return json.load(open(p, encoding='utf-8'))


def rewritten(m, code):
    """the page after one pass of the rule, and the edits it made"""
    pg = page(code)
    c = card(code)
    cb = str((c.get('eps') or {}).get('basis', '')) if isinstance(c.get('eps'), dict) else ''
    new, changed, _cn = m.guard_page(pg, m.num(c.get('price')), m.card_price_date(c), code, cb)
    return new, changed, pg


def rewrite_checks(m):
    taqa, tch, _ = rewritten(m, 'TAQA')
    rel = [c for c in tch if c[1] == 'period_relabel']
    drp = [c for c in tch if c[1] == 'period_drop']
    raw = json.dumps(taqa, ensure_ascii=False)
    check('TAQA rewrite: two sentences relabelled and the base-less multiple dropped', len(rel) == 2 and len(drp) == 1, '%d relabel, %d drop' % (len(rel), len(drp)))
    check('TAQA rewrite: the 274x with no base in its sentence is gone', '274 \u0645\u0631\u0629' not in raw, '')
    check('TAQA rewrite: the book multiple beside it survives', '9.2 \u0645\u0631\u0629' in raw, '')
    check('TAQA rewrite: the written page says nine months', raw.count('\u0631\u0628\u062d 9 \u0634\u0647\u0648\u0631') >= 2, str(raw.count('\u0631\u0628\u062d 9 \u0634\u0647\u0648\u0631')))
    check('TAQA rewrite: no figure moved with the label', not [c for c in tch if c[1] in ('pe_x', 'book_x', 'book_pct')], str([c[1] for c in tch]))

    sugr, sch, _ = rewritten(m, 'SUGR')
    srel = [c for c in sch if c[1] == 'period_relabel']
    sdrp = [c for c in sch if c[1] == 'period_drop']
    sraw = json.dumps(sugr, ensure_ascii=False)
    check('SUGR rewrite: two multiples dropped, nothing relabelled', len(sdrp) == 2 and not srel, '%d drop, %d relabel' % (len(sdrp), len(srel)))
    check('SUGR rewrite: no multiple is left beside a year-profit base', '\u0645\u0631\u0629 \u0631\u0628\u062d \u0627\u0644\u0633\u0646\u0629' not in sraw, str(sraw.count('\u0645\u0631\u0629 \u0631\u0628\u062d \u0627\u0644\u0633\u0646\u0629')))
    check('SUGR rewrite: the book multiple beside it survives', '3.1 \u0645\u0631\u0629 \u0627\u0644\u0642\u064a\u0645\u0629 \u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629' in sraw, '')
    check('SUGR rewrite: the base itself is left alone, because its provenance is a separate question', '0.49 \u062c\u0646\u064a\u0647 \u0644\u0644\u0633\u0647\u0645' in sraw, '')

    _n2, ch2, _ = rewritten(m, 'TAQA')
    pg2 = page('TAQA')
    c = card('TAQA')
    new2, ch2, _ = m.guard_page(json.loads(json.dumps(taqa)), m.num(c.get('price')), m.card_price_date(c), 'TAQA')
    check('the rewrite is idempotent: a second pass over its own output changes nothing', not [x for x in ch2 if x[1].startswith('period_')], str([x[1] for x in ch2]))




def book_checks(m):
    """a book multiple on a page that prints no book value anywhere comes out; one whose base is printed stays"""
    egsa, ech, _ = rewritten(m, 'EGSA')
    edrop = [c for c in ech if c[1] == 'book_drop_book']
    eraw = json.dumps(egsa, ensure_ascii=False)
    check('EGSA: the book multiple comes out of both sentences', len(edrop) == 2, '%d book drops' % len(edrop))
    check('EGSA: neither rewritten sentence still carries the 0.52x', not any('0.52' in c[3] for c in edrop), str([c[3][:60] for c in edrop]))
    check('EGSA: the price it sat beside survives', '9.00' in eraw, '')

    mosc, mch, _ = rewritten(m, 'MOSC')
    mdrop = [c for c in mch if c[1] == 'book_drop_book']
    mraw = json.dumps(mosc, ensure_ascii=False)
    check('MOSC: its 10.8x stays, because the page prints the book value it is computed from', not mdrop and '10.8 \u0645\u0631\u0629' in mraw, '%d book drops' % len(mdrop))

    _n, ch2, _ = m.guard_page(json.loads(json.dumps(egsa)), m.num(card('EGSA').get('price')), m.card_price_date(card('EGSA')), 'EGSA')
    check('the book rewrite is idempotent', not [x for x in ch2 if x[1].startswith('book_')], str([x[1] for x in ch2]))


def basis_checks(m):
    """a book multiple on a standalone-basis page says so when the card beside it is consolidated"""
    lc, lch, _ = rewritten(m, 'LCSW')
    lb = [c for c in lch if c[1] == 'basis_standalone']
    lraw = json.dumps(lc, ensure_ascii=False)
    check('LCSW: the book sentence names the standalone accounts', len(lb) == 1 and '\u0639\u0644\u0649\u0020\u0627\u0644\u0642\u0648\u0627\u0626\u0645\u0020\u0627\u0644\u0645\u0633\u062a\u0642\u0644\u0629' in lraw, '%d basis edits' % len(lb))
    check('LCSW: the multiple and the price are untouched', '1.00 ' in lraw and '28.97' in lraw, '')

    of, och, _ = rewritten(m, 'OFH')
    ob = [c for c in och if c[1] == 'basis_standalone']
    check('OFH: both copies of the sentence name the standalone accounts', len(ob) == 2, '%d basis edits' % len(ob))
    check('OFH: the words land after the bracketed base, not inside it', not any('\u0627\u0644\u0642\u064a\u0645\u0629\u0020\u0627\u0644\u062f\u0641\u062a\u0631\u064a\u0629  ' in c[3] for c in ob), '')

    _n, ch2, _ = m.guard_page(json.loads(json.dumps(lc)), m.num(card('LCSW').get('price')), m.card_price_date(card('LCSW')), 'LCSW', str((card('LCSW').get('eps') or {}).get('basis', '')))
    check('the basis rewrite is idempotent', not [x for x in ch2 if x[1].startswith('basis_')], str([x[1] for x in ch2]))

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

    rewrite_checks(m)
    book_checks(m)
    basis_checks(m)

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
