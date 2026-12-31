#!/usr/bin/env python3
"""A multiple printed on a page is computed from the base its own sentence prints, at the card's price.

Main, 27 December 2026: "a sentence's multiple is computed from the base its own sentence prints, at render, so it
cannot survive its price. Where a page cannot compute it, the sentence says so rather than printing a number that
was true yesterday."

The close build of 27 December is the case: GMCI's sentence moved from «السعر 1.56 ... حوالي 4.3 مرة الدفاتر (قيمة
دفترية 0.3592)» to «السعر 1.50 ... حوالي 4.3 مرة الدفاتر», and 1.50 / 0.3592 is 4.18, not 4.3. 4.3 was right at the
old price. Repairing pages by hand recreates the fault at the next close, so the rule is applied to the sentence and
this file asserts it on its own fixtures - not on whatever state the repo's pages happen to be in, because a page that
was already repaired proves nothing about the rule.

  1. the figure follows the sentence's own base at the card's price (GMCI)
  2. the base the sentence prints governs, not the card's own base (GMCI's second figure divides by its 0.09)
  3. a sentence the check could not even see is in the population now (GOUR's «مرة القيمة الدفترية 0.9762»), and the
     two figures that sentence and its neighbour print for one ratio end up as one number
  4. a figure whose sentence prints no base is not guessed at, and is reported instead
  5. the price a multiple was computed at, printed in its bracket, is moved to the card's price and the multiple
     recomputed beside it
  6. a field with more than one sentence is edited in the right sentence (CPME's «بالكامل» became «با3.27ل» when the
     span was read sentence-relative and applied to the field)
  7. a second pass changes nothing, and the check that reads the pages agrees with the result

Run: python3 test_page_ratio_rule.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))

GMCI = 'السعر 1.50 (إقفال 27 ديسمبر 2026) حوالي 4.3 مرة الدفاتر (قيمة دفترية 0.3592).'
GMCI_OWN = 'القيمة الدفترية 0.09 جنيه والسعر حوالي 17.3 مرة الدفاتر'
GOUR_A = 'السعر حوالي 13.75 مرة القيمة الدفترية 0.9762. السعر حوالي 19.1 مرة ربح السنة (0.7038).'
GOUR_B = 'السعر حوالي 18.5 مرة ربح السنة (0.7038) وحوالي 13.31 مرة القيمة الدفترية (على 0.9762).'
CPME = ('الشركة كسبت 150 مليون جنيه في 9 شهور 2026 مقابل 3.58 مليون في نفس الفترة، والزيادة مش من تشغيل عادي '
        'بالكامل. حقوق المساهمين 3.27 مليار على 301,901,950 سهم، يعني قيمة دفترية 10.8313 جنيه، والسعر 35.41 '
        'يعني حوالي 3.33 مرة الدفاتر.')
BRACKET = 'السعر حوالي 4.2 مرة القيمة الدفترية (71.01 على 16.9).'
# the same fault in a different spelling: a bare bracket after the noun is the EPS, and the parser used to accept
# only «جنيه للسهم». ABUK prints 7.6 where 70.15 / 9.35 = 7.5, and 7.6 is 71.06 / 9.35 - the close before.
EPS_BARE = 'السعر حوالي 7.6 مرة ربح السنة (9.35) وحوالي 3.3 مرة القيمة الدفترية (على 21.24).'
# a figure whose sentence prints no basis at all: the number stays, and the page carries the marker
NO_BASIS = 'السعر حوالي 9.3 مرة ربح السنة، من غير رقم أساس على السطر.'


def build():
    tmp = tempfile.mkdtemp(prefix='ratio-rule-')
    pages = os.path.join(tmp, 'studies_rest', 'studies_rest', 'pages')
    pb = os.path.join(tmp, 'studies_rest', 'studies_rest', 'pb')
    os.makedirs(pages)
    os.makedirs(pb)
    cards = {'GMCI': 1.50, 'GOUR': 12.78, 'CPME': 35.41, 'ABUK': 70.15, 'EAST': 32.38}
    for code, price in cards.items():
        json.dump({'code': code, 'price': price, 'price_date': '2026-12-27'},
                  open(os.path.join(pb, code + '.json'), 'w'), ensure_ascii=False)
    json.dump({'stocks': {'GMCI': {'dec_ar': {'down': [None, GMCI]},
                                   'fin_items_ar': [{'effect': GMCI_OWN}]}}},
              open(os.path.join(pages, 'GMCI.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'stocks': {'GOUR': {'price_to_book_ar': GOUR_A,
                                   'market_assumption': {'assumptions_ar': [None, None, GOUR_B]}}}},
              open(os.path.join(pages, 'GOUR.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'stocks': {'CPME': {'fin_summary_ar': CPME}}},
              open(os.path.join(pages, 'CPME.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'stocks': {'EAST': {'price_to_book_ar': NO_BASIS}}},
              open(os.path.join(pages, 'EAST.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump({'stocks': {'ABUK': {'market_assumption': {'assumptions_ar': [None, None, BRACKET]},
                                   'risks_ar': [EPS_BARE]}}},
              open(os.path.join(pages, 'ABUK.json'), 'w'), ensure_ascii=False, indent=1)
    # THE FIXTURE DECLARES ITS OWN POPULATION (31 December 2026): page_ratio_rule now fails when the pages on
    # disk are not the pages index.json says exist, so a fixture without an index is a fixture that cannot run.
    json.dump({'session': 'fixture', 'ready': ['GMCI', 'GOUR', 'CPME', 'EAST', 'ABUK']},
              open(os.path.join(pages, 'index.json'), 'w'), ensure_ascii=False, indent=1)
    return tmp


def run(root):
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'page_ratio_rule.py'), root],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.splitlines()[0])


def text(root, code, path):
    o = json.load(open(os.path.join(root, 'studies_rest', 'studies_rest', 'pages', code + '.json'),
                       encoding='utf-8'))['stocks'][code]
    for part in path.split('.'):
        if '[' in part:
            k, i = part[:-1].split('[')
            o = o[k][int(i)]
        else:
            o = o[part]
    return o


def main():
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import page_ratio_rule as G
    t = build()
    try:
        first = run(t)
        assert first['figures_changed'] >= 5, first

        # 1 + 2. GMCI: the sentence's own base at the card's price, and the base it prints rather than the card's
        gmci = text(t, 'GMCI', 'dec_ar.down[1]')
        assert 'حوالي 4.2 مرة الدفاتر' in gmci, gmci
        assert 'حوالي 4.3 مرة الدفاتر' not in gmci, 'the multiple that was right at 1.56 survived at 1.50: %s' % gmci
        assert '1.50' in gmci, 'the price claim must be untouched: %s' % gmci
        own = text(t, 'GMCI', 'fin_items_ar[0].effect')
        assert 'حوالي 16.7 مرة الدفاتر' in own, 'the sentence\'s own 0.09 governs, not the card\'s 0.3592: %s' % own

        # 3. GOUR: the shape that used to leave the population, and two figures for one ratio ending as one number
        a = text(t, 'GOUR', 'price_to_book_ar')
        b = text(t, 'GOUR', 'market_assumption.assumptions_ar[2]')
        assert 'حوالي 13.09 مرة القيمة الدفترية 0.9762' in a, 'GOUR must print 13.09, it reads: %s' % a
        assert '13.09 مرة القيمة الدفترية' in b, b
        assert '13.75' not in a and '13.31' not in b, (a, b)

        # 4. no base printed, no guess, and it is reported
        nb = 'السعر حوالي 9.3 مرة ربح السنة، من غير رقم أساس على السطر.'
        new, changed, cannot = G.rewrite_field(nb, 12.78, None, 'GOUR')
        assert changed == [] and new == nb, 'a figure with no base must not be touched: %s' % (changed,)
        assert cannot, 'a figure with no base must be reported, not silently kept'

        # 5. the price printed in the bracket moves to the card's price, and the multiple beside it follows
        ab = text(t, 'ABUK', 'market_assumption.assumptions_ar[2]')
        assert '70.15' in ab, 'the bracket price must be the card\'s: %s' % ab
        assert '71.01' not in ab, ab
        assert 'حوالي 4.15 مرة القيمة الدفترية' in ab or 'حوالي 4.2 مرة القيمة الدفترية' in ab, ab

        # 5b. the bare bracket after the noun is the EPS: 70.15 / 9.35 = 7.5, and the page printed 7.6
        r = text(t, 'ABUK', 'risks_ar[0]')
        assert 'حوالي 7.5 مرة ربح السنة (9.35)' in r, 'the earnings multiple must follow its own bracket: %s' % r
        assert '7.6 مرة' not in r, r

        # 6. the right sentence, and only the right characters
        c = text(t, 'CPME', 'fin_summary_ar')
        assert 'بالكامل' in c, 'the word beside the figure was overwritten: %s' % c
        assert 'با3.27ل' not in c, 'the span was applied to the field instead of the sentence: %s' % c
        assert 'حوالي 3.27 مرة الدفاتر' in c, c

        # 6b. the page says what is true of it: a figure with no basis keeps its number and the page carries the
        # marker, and a page whose figures all have a basis carries none
        east = json.load(open(os.path.join(t, 'studies_rest', 'studies_rest', 'pages', 'EAST.json'), encoding='utf-8'))['stocks']['EAST']
        assert east.get('basis_unstated_ar') == '\u0623\u0631\u0642\u0627\u0645 \u0645\u0646 \u063a\u064a\u0631 \u0623\u0633\u0627\u0633 \u0645\u0630\u0643\u0648\u0631', east.get('basis_unstated_ar')
        assert '9.3' in east['price_to_book_ar'], 'the figure stays, only the marker is added: %s' % east['price_to_book_ar']
        gmci = json.load(open(os.path.join(t, 'studies_rest', 'studies_rest', 'pages', 'GMCI.json'), encoding='utf-8'))['stocks']['GMCI']
        assert 'basis_unstated_ar' not in gmci, 'a page whose figures all have a basis must not carry the marker'

        # 7. idempotent, and the independent check agrees
        second = run(t)
        assert second['figures_changed'] == 0, second
        chk = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'pages_price_check.py'), t],
                             capture_output=True, text=True)
        assert 'disagreeing figures 0' in chk.stdout, chk.stdout
        print('PASS page ratio rule: every case held -', first)
    finally:
        shutil.rmtree(t, ignore_errors=True)


if __name__ == '__main__':
    main()
