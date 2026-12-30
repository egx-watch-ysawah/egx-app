#!/usr/bin/env python3
"""A percentage over a printed range is computed from the card's price and the range the sentence prints.

HDBK printed 55% where its own 97.02 over the printed top of 62.8 is 54.49%, so 54%: one percent, one page, written by
the 27 December close build and left behind when the price moved. The rule derives it, leaves an agreeing sentence
alone, does not touch a percentage whose own base sits in brackets between the range and the figure, and is idempotent.
"""
import sys
sys.path.insert(0, 'scripts')
from page_pct_rule import rewrite_text
from page_pct_check import check_page

fails = []


def check(name, cond):
    print(('PASS ' if cond else 'FAIL ') + name)
    if not cond:
        fails.append(name)


# 1. the real sentence
t = 'نطاق القيمة 39.8 إلى 62.8 جنيه للسهم، والسعر 97.02 فوق النطاق كله بحوالي 55%، وهو حوالي 203% من القيمة الدفترية 47.75. ثقة متوسطة.'
new, ch = rewrite_text(t, 97.02)
check('HDBK: 55% becomes 54%, and the book percentage is untouched',
      'بحوالي 54%' in new and '203%' in new and len(ch) == 1)

# 2. an agreeing sentence is left byte for byte
new2, ch2 = rewrite_text(new, 97.02)
check('already right: nothing rewritten', new2 == new and not ch2)

# 3. a parenthesised base between the range and the percentage means it is not the range's
t3 = 'نطاق القيمة 39.8 إلى 62.8 جنيه للسهم، والسعر 97.02 فوق النطاق (على أساس 70%) بحوالي 55%.'
new3, ch3 = rewrite_text(t3, 97.02)
check('a bracket between: skipped', new3 == t3 and not ch3)

# 4. idempotent
once, _ = rewrite_text(t, 97.02)
twice, ch4 = rewrite_text(once, 97.02)
check('idempotent', twice == once and not ch4)

print('page pct rule: %d failure(s)' % len(fails))
sys.exit(1 if fails else 0)
