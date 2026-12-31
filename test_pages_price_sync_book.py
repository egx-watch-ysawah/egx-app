#!/usr/bin/env python3
"""test_pages_price_sync_book.py: a multiple beside a rewritten price moves with it, or the sentence is refused.

THE FAULT THIS EXISTS FOR (31 December 2026). scripts/pages_price_sync.py rewrites the price inside a page's
sentences to the card's price. TAQA's summary line printed «السعر 13.67 جنيه (إغلاق 29 ديسمبر 2026) حوالي 9.1 مرة
القيمة الدفترية 1.5011 وحوالي 274 مرة ربح السنة المحسوب» and the pass moved the price and the date to the 30 December
close while leaving 9.1 and 274 where the author put them. A reader can divide 13.75 by 1.5011 and get 9.16, so the
sentence contradicted its own arithmetic in the one place it shows it. The book-multiple pattern only accepted
«مرة الدفترية», not the «مرة القيمة الدفترية» every page in this shape prints.

THE RULE, which is what this test pins:
  - a multiple whose base the same sentence prints is recomputed and moves with the price;
  - a multiple whose base is only named in words cannot be recomputed, so the WHOLE sentence is left as its author
    wrote it, price and date included, and the refusal is reported rather than swallowed.

THE NEGATIVE CONTROL is the second half: pointed at the script as it stood before this change (--script PATH), case 1
fails, because the price moves and the ratio does not. Without that, a test that passes on both trees would prove
nothing about which tree it was reading.

Usage: python3 test_pages_price_sync_book.py [--script scripts/pages_price_sync.py]
"""
import argparse
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FAILS = []


def check(name, ok, detail=''):
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, (' - ' + detail) if detail else ''))
    if not ok:
        FAILS.append(name)


def load(path):
    sys.path.insert(0, os.path.join(HERE, 'scripts'))
    spec = importlib.util.spec_from_file_location('pps_under_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--script', default=os.path.join(HERE, 'scripts', 'pages_price_sync.py'))
    a = ap.parse_args()
    m = load(a.script)
    price, pdate = 13.75, (2026, 12, 30)

    book_only = 'السعر 13.67 جنيه (إغلاق 29 ديسمبر 2026) حوالي 9.1 مرة القيمة الدفترية 1.5011.'
    new, ch, un = m.rewrite_text(book_only, price, pdate, code='TAQA')
    check('case 1: the price moves to the card price', '13.75' in new, new[:80])
    check('case 1: the close date moves with it', '30 ديسمبر 2026' in new, new[:80])
    check('case 1: the book multiple moves with the price', 'حوالي 9.2 مرة' in new,
          'expected 13.75 / 1.5011 = 9.16 -> 9.2; got: ' + new[:120])
    check('case 1: the change is recorded, not just made', any(c[0] == 'book_x' for c in ch), str(ch))

    book_and_earn = ('السعر 13.67 جنيه (إغلاق 29 ديسمبر 2026) حوالي 9.1 مرة القيمة الدفترية 1.5011 وحوالي 274 مرة '
                     'ربح السنة المحسوب (للمقارنة بس).')
    new2, ch2, un2 = m.rewrite_text(book_and_earn, price, pdate, code='TAQA')
    check('case 2: a sentence whose other multiple has no printed base is refused whole', new2 == book_and_earn, new2[:120])
    check('case 2: and nothing in it is rewritten', not ch2, str(ch2))
    check('case 2: and the refusal is reported', any(u[0] == 'multiple_without_base' for u in un2), str(un2)[:120])

    plain = 'السعر 13.75 جنيه (إغلاق 30 ديسمبر 2026) حوالي 9.2 مرة القيمة الدفترية 1.5011.'
    new3, ch3, un3 = m.rewrite_text(plain, price, pdate, code='TAQA')
    check('case 3: a sentence already in sync is untouched and records nothing', new3 == plain and not ch3, str(ch3))

    print('\n%d failure(s)' % len(FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
