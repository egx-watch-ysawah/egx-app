#!/usr/bin/env python3
"""A printed earnings multiple is a disagreement only outside the band its own printed EPS allows.

FNAR prints 169.8 from an EPS of 0.06 at a card price of 9.37. 9.37 / 0.06 = 156.17, so the midpoint says 156, but 0.06
at two decimals covers 0.055 to 0.065, which at 169.8 implies a price from 9.34 to 11.04 - and 9.37 is inside that. The
page cannot decide it, so the figure keeps its number and the record says why. CCRS at 2.21 / 0.26 = 8.5 against a
printed 7.7 implies 2.00, and 0.26 at two decimals only allows 1.99 to 2.02: that one is outside, and it is a multiple
computed at a close the stock has left.
"""
import sys
sys.path.insert(0, 'scripts')
from pages_price_check import check_text

fails = []


def check(name, cond):
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond:
        fails.append(name)


def kinds(text, price):
    return [(w, p, k) for w, p, e, k, a, b in check_text(text, price, None, 'X') if w.startswith('pe')]


# 1. FNAR: inside the band the printed EPS allows -> banded, not a disagreement
k = kinds('السعر حوالي 169.8 مرة ربح السنة المحسوب 0.06.', 9.37)
check('FNAR: inside the band, reported as band', k and k[0][0] == 'pe_x_band' and k[0][2] == 'band')

# 2. CCRS: outside it -> a real claim to compare
k = kinds('السعر حوالي 7.7 مرة ربح السنة المحسوب 0.26.', 2.21)
check('CCRS: outside the band, a pe_x claim', k and k[0][0] == 'pe_x' and k[0][2] == 'value')

# 3. the same page after the rule writes the midpoint is inside the band again - which is why the record must not read
#    the band alone to decide that a figure was never computed
k = kinds('السعر حوالي 8.5 مرة ربح السنة المحسوب 0.26.', 2.21)
check('CCRS after the write: inside the band, and that is expected', k and k[0][0] == 'pe_x_band')

# 4. a 4-decimal EPS carries a narrow band, so a stale multiple stays outside it (GIHD)
k = kinds('السعر حوالي 12.5 مرة ربح السنة المحسوب 3.67.', 52.2)
check('GIHD: a narrow base band does not excuse a stale multiple', k and k[0][0] == 'pe_x')

print('page ratio band: %d failure(s)' % len(fails))
sys.exit(1 if fails else 0)
