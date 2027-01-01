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
# THE TWO FAULTS OF 1 JANUARY 2027, each pinned so it cannot come back silently.
# 1. A NULL ROCE WAS DEREFERENCED. The guard tested `not isinstance(r, dict)` and then read r.get('reason_ar') in its own
#    body, so a record with no roce raised AttributeError instead of being skipped - and a crash reads to the next person
#    as "the rule ran and moved nothing".
try:
    w8, why8, _ = V.decide({'roce': None, 'fcf': {'value': 500.0, 'ocf': 900.0, 'capex': 400.0}}, row_below)
    check(w8 is None and 'no ROCE at all' in why8, 'a record with no ROCE is refused by name, not crashed: %s' % why8[:70])
except Exception as e:
    check(False, 'a record with no ROCE raised %s instead of being refused' % type(e).__name__)
try:
    w9, why9, _ = V.decide({'roce': {'value': 18.0, 'operating_profit': 1800.0, 'capital_employed': 10000.0}, 'fcf': None}, row_below)
    check(w9 is None and 'no free cash flow at all' in why9, 'a record with no FCF is refused by name, not crashed: %s' % why9[:70])
except Exception as e:
    check(False, 'a record with no FCF raised %s instead of being refused' % type(e).__name__)

# 2. A NON-RECORD KEY IS NAMED AS SKIPPED, NOT COUNTED AS A RECORD. _source_rule sits at the top level of
#    capital_returns.json as a string; one tally counted it as a 90th record and this script would have called it "the
#    record is empty". The run now names it and the record count excludes it.
import json as _json, tempfile, subprocess as _sp
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, 'fairvalue'))
    rec = {'roce': {'value': 18.0, 'operating_profit': 1800.0, 'capital_employed': 10000.0},
           'fcf': {'value': 500.0, 'ocf': 900.0, 'capex': 400.0}}
    _json.dump({'_source_rule': 'a note about the file, not a stock', 'AAA': rec},
               open(os.path.join(d, 'fairvalue', 'capital_returns.json'), 'w', encoding='utf-8'))
    _json.dump({'rows': {'AAA': row_below}}, open(os.path.join(d, 'fairvalue', 'ranges_slim.json'), 'w', encoding='utf-8'))
    r = _sp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts', 'verdict_gen.py'), d, '--check'],
                stdout=_sp.PIPE, stderr=_sp.STDOUT, text=True)
    check('SKIPPED KEY _source_rule' in r.stdout, 'the non-record key is named as skipped: %s' % r.stdout.strip().splitlines()[0][:90])
    check('records: 1,' in r.stdout, 'and it is not counted as a record: %s' % r.stdout.strip().splitlines()[0][:90])
    check(r.returncode == 0, 'the run exits 0 when every record was judged (%s)' % r.returncode)

print('FAILED %d' % fails if fails else 'all assertions passed')
sys.exit(1 if fails else 0)
