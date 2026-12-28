#!/usr/bin/env python3
"""test_verdict_gen.py: the verdict writer must be able to refuse, and must refuse for the right reason."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import verdict_gen as V
fails = 0
def check(c, m):
    global fails
    print(('PASS ' if c else 'FAIL ') + m)
    if not c: fails += 1
good_rec = {'roce': {'value': 18.0, 'operating_profit': 1800.0, 'capital_employed': 10000.0},
            'fcf': {'value': 500.0, 'ocf': 900.0, 'capex': 400.0}}
row_below = {'price': 9.0, 'range': {'low': 10.0, 'base': 11.0, 'high': 12.0}}
row_inside = {'price': 11.0, 'range': {'low': 10.0, 'base': 11.0, 'high': 12.0}}
row_above = {'price': 13.0, 'range': {'low': 10.0, 'base': 11.0, 'high': 12.0}}
w, why, bar = V.decide(good_rec, row_below)
check(w == 'ادخل', 'a reproducing record below its band gets ادخل (%r)' % w)
check('النطاق' in why and 'العتبة' in bar, 'the word carries its reason and its bar')
w2, _, _ = V.decide(good_rec, row_inside)
check(w2 == 'استنى', 'inside the band is استنى (%r)' % w2)
w3, _, _ = V.decide(good_rec, row_above)
check(w3 == 'متدخلش', 'above the band is متدخلش (%r)' % w3)
bad = {'roce': {'value': 18.0, 'operating_profit': 100.0, 'capital_employed': 10000.0},
       'fcf': {'value': 500.0, 'ocf': 900.0, 'capex': 400.0}}
w4, why4, _ = V.decide(bad, row_below)
check(w4 is None, 'a ROCE that does not reproduce produces NO word')
check('does not reproduce' in why4, 'and says why: %s' % why4[:70])
norec = {'roce': {'value': 18.0}, 'fcf': {'value': 500.0, 'ocf': 900.0, 'capex': 400.0}}
w5, why5, _ = V.decide(norec, row_below)
check(w5 is None and 'inputs' in why5, 'missing inputs produce no word: %s' % why5[:60])
w6, why6, _ = V.decide(good_rec, {'price': 9.0})
check(w6 is None and 'range' in why6, 'no band produces no word: %s' % why6[:50])
warn = dict(good_rec); warn['warning_ar'] = 'تحفظ'
w7, _, _ = V.decide(warn, row_below)
check(w7 == 'استنى', 'a warning keeps the word off ادخل (%r)' % w7)
print('FAILED %d' % fails if fails else 'all assertions passed')
sys.exit(1 if fails else 0)
