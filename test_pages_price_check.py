"""pages_price_check must not read a multiple of book as a price.

«السعر 4.4 مرة الدفاتر» says the price is 4.4 times book. The check took the first number after «السعر» as the
price and failed GMCI and GSSC on 11 December 2026 for sentences that were right. A check that fails a correct
sentence gets switched off, and then it protects nothing - the same repair PP3 and check_card_dates needed.

What it must still catch is the thing it exists for: a price printed beside a figure that has moved.

Usage: python3 test_pages_price_check.py
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
from pages_price_check import check_text  # noqa: E402

fails = []


def t(name, ok, x=None):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  %r' % (x,)))
    if not ok:
        fails.append(name)


# THE THIRD ELEMENT IS THE VALUE, NOT A STRING (24 December 2026). Until 60fe703 the check compared a printed figure
# with the value pre-rounded to that figure's own precision, which failed a correct page forever: '%.0f' % 358.5 is
# 358 half-to-even while the page prints 359. The comparison is now printed literal against the value, so these
# expectations carry floats. A test that expects the formatted string again would restore the defect.
def claims(text, price, pdate=(2026, 12, 9)):
    return [(w, p, e) for w, p, e, _k, _a, _b in check_text(text, price, pdate)]

# 1. the multiple on its own: not a price claim
c = claims('السعر 4.4 مرة الدفاتر، وأعلى من أعلى مضاعف في المجموعة (2.60).', 1.48)
t('«السعر 4.4 مرة الدفاتر» makes no price claim', not any(x[0] == 'price' for x in c), c)
# and the multiple inside it is not skipped: 25 December 2026, this sentence is GMCI's, and the check used to drop the
# whole sentence because its price phrase read «السعر حوالي» rather than «السعر <n>». The figure a page prints and this
# check cannot compute is now reported, which is the only way it ever gets fixed.
t('«السعر 4.4 مرة الدفاتر» reports the multiple it cannot compute as unread',
  ('book_x_unread', '4.4', None) in c, c)

# 2. the price and the multiple in one sentence: the price is the claim
c = claims('السعر 1.48 يعني حوالي 4.4 مرة الدفاتر.', 1.48)
t('the price beside its multiple is the claim, and it passes', ('price', '1.48', 1.48) in c and not any(x[0] == 'book_x' for x in c), c)
t('a multiple of book with no base in its sentence is reported unread, not skipped', ('book_x_unread', '4.4', None) in c, c)

# 3. and the same sentence with a stale price still fails
c = claims('السعر 1.68 يعني حوالي 4.09 مرة الدفاتر.', 1.67)
t('a stale price beside its multiple is still caught', ('price', '1.68', 1.67) in c, c)

# 4. a plain price sentence is untouched
c = claims('السعر 231.00 جوه النطاق (182.54 لـ410.20).', 231.0)
t('a plain price sentence still compares', ('price', '231.00', 231.0) in c, c)

# 5. the dated sentence still owns its figures, multiple or not
c = claims('السعر 8.94 (إقفال 9 ديسمبر 2026) حوالي 0.52 مرة القيمة الدفترية.', 8.94, (2026, 11, 26))
t('a close date that disagrees with the card is still a date claim',
  any(w == 'close_date' for w, _p, _e in c), c)

print('FAILURES: %d' % len(fails))
sys.exit(1 if fails else 0)
