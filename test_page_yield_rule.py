#!/usr/bin/env python3
"""A dividend yield is computed from the per-share amount the page prints and the card's close.

The two faults this holds, both found on the served pages on 30 December 2026: ISMQ printed «حوالي 5.2% من سعر 6.72»
beside a card at 6.55 (6.72 was the 9 December close), and MBSC printed «حوالي 6.2% ... على سعر 330» where its own
20.34 over 316.98 is 6.4%. The rule derives both numbers; this test proves it derives them, leaves a sentence with no
per-share amount alone, and is idempotent - a rule that rewrites on its second run is setting a value, not computing one.
"""
import sys
sys.path.insert(0, 'scripts')
from page_yield_rule import rewrite_text

fails = []


def check(name, cond):
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond:
        fails.append(name)


# 1. the item's printed dividend is the base when the sentence prints none (ISMQ)
t = 'حوالي 5.2% من سعر 6.72 (حسابنا).'
new, ch, cn = rewrite_text(t, 6.55, 0.35)
check('ISMQ: 0.35 / 6.55 is 5.3%, and the price becomes the card\'s', new == 'حوالي 5.3% من سعر 6.55 (حسابنا).' and len(ch) == 1)

# 2. the per-share amount in the sentence is the base (MBSC)
t = ('توزيعات للمساهمين 1,051.2 مليون في 9 شهور (20.34 جنيه للسهم، من غير 19.6 مليون حصة العاملين ومجلس الإدارة)، '
     'حوالي 6.2% من القيمة السوقية على سعر 330.')
new, ch, cn = rewrite_text(t, 316.98, None)
check('MBSC: 20.34 / 316.98 is 6.4%, and the price becomes 316.98', 'حوالي 6.4% من القيمة السوقية على سعر 316.98' in new)

# 3. a percent that already agrees is left byte for byte, price included (CIRA at the card's price)
t = '(0.5353 جنيه للسهم، حوالي 1.4% على سعر 37.7)'
new, ch, cn = rewrite_text(t, 37.7, None)
check('CIRA: nothing to change, nothing rewritten', new == t and not ch and not cn)

# 4. no per-share amount anywhere is underivable, not a guess
t = 'حوالي 5.2% من سعر 6.72 (حسابنا).'
new, ch, cn = rewrite_text(t, 6.55, None)
check('no base: left alone and reported', new == t and not ch and len(cn) == 1)

# 5. idempotent: the second pass over its own output changes nothing
for t, price, div in ((('حوالي 5.2% من سعر 6.72 (حسابنا).'), 6.55, 0.35),
                      (('(20.34 جنيه للسهم)، حوالي 6.2% من القيمة السوقية على سعر 330.'), 316.98, None)):
    once, _, _ = rewrite_text(t, price, div)
    twice, ch2, _ = rewrite_text(once, price, div)
    check('idempotent: %s' % once[:38], twice == once and not ch2)

print('page yield rule: %d failure(s)' % len(fails))
sys.exit(1 if fails else 0)
