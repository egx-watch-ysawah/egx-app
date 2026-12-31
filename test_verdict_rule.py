#!/usr/bin/env python3
"""test_verdict_rule.py: pins the verdict rule in both directions.

Each assertion prints PASS or FAIL, which is what scripts/card_test_gate.py counts. The rule itself lives in
scripts/verdict_rule.py and its text lives in the record (verdict_rule_ar); this suite pins the behaviour, including the
cases where the rule must REFUSE, because a rule that only proves it can decide cannot tell a fix from a classifier that
decides everything.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE
sys.path.insert(0, os.path.join(HERE, 'scripts'))
import verdict_rule as V  # noqa: E402

n = [0, 0]


def ok(cond, msg):
    n[0 if cond else 1] += 1
    print(('PASS ' if cond else 'FAIL ') + msg)


BAND_IN = {'status': 'range', 'price_marker': 'inside', 'confidence_level': 'medium'}
BAND_OUT_STRONG = {'status': 'range', 'price_marker': 'above', 'confidence_level': 'medium'}
BAND_OUT_WEAK = {'status': 'range', 'price_marker': 'above', 'confidence_level': 'very_weak_to_weak'}
BAND_NONE = {'status': 'no_range', 'price_marker': None, 'confidence_level': 'none'}


def rec(roce=20.0, fcf=1000.0, months=9, ocf=2000.0, capex=-1000.0, **kw):
    r = {'roce': {'value': roce}, 'fcf': {'value': fcf}, 'period_months': months}
    if ocf is not None and capex is not None:
        r['fcf']['ocf'] = ocf
        r['fcf']['capex'] = capex
    r.update(kw)
    return r


# 1. the bar is pro-rated to the period the statements cover
ok(V.verdict_for('X', rec(roce=12.0, months=9), {'X': BAND_IN})[0] == 'ادخل',
   '12% passes the 11.25% bar for nine months')
ok(V.verdict_for('X', rec(roce=12.0, months=12), {'X': BAND_IN})[0] == 'متدخلش',
   'the same 12% fails the 15% bar for twelve months')

# 2. a bare fcf is a refusal, and the refusal names the field
w, why = V.verdict_for('X', rec(ocf=None, capex=None), {'X': BAND_IN})
ok(w is None and why == 'fcf: bare fcf', 'a value with no ocf and no capex is refused by name (%s)' % why)

# 3. a value whose components do not reproduce it is refused, not trusted
w, why = V.verdict_for('X', rec(fcf=5000.0, ocf=2000.0, capex=-1000.0), {'X': BAND_IN})
ok(w is None and 'do not reproduce' in why, 'ocf/capex that do not add up to the value are refused (%s)' % why)

# 4. capex stored negative: value = ocf + capex, which is how the records hold it
w, _ = V.verdict_for('X', rec(fcf=-1000.0, ocf=2000.0, capex=-3000.0), {'X': BAND_IN})
ok(w == 'متدخلش', 'negative capex is read as ocf + capex, and a negative free cash flow fails quality')

# 5. the band decides between the remaining words
ok(V.verdict_for('X', rec(), {'X': BAND_IN})[0] == 'ادخل', 'quality passed and price inside the band = ادخل')
ok(V.verdict_for('X', rec(), {'X': BAND_OUT_STRONG})[0] == 'متدخلش', 'quality passed, price outside, medium confidence = متدخلش')
ok(V.verdict_for('X', rec(), {'X': BAND_OUT_WEAK})[0] == 'استنى', 'quality passed, price outside, weak confidence = استنى')
ok(V.verdict_for('X', rec(), {'X': BAND_NONE})[0] == 'استنى', 'quality passed and no band = استنى')

# 6. a record that refuses itself is never given a word
w, why = V.verdict_for('X', rec(refusal_ar='لا'), {'X': BAND_IN})
ok(w is None and 'refusal_ar' in why, 'a record carrying refusal_ar is refused, whatever its numbers say')

# 7. the real tree: the two words that survived verification, and the one that did not
cr = json.load(open(os.path.join(ROOT, 'fairvalue/capital_returns.json'), encoding='utf-8'))
band = (json.load(open(os.path.join(ROOT, 'fairvalue/ranges_slim.json'), encoding='utf-8')).get('rows') or {})
ok(V.verdict_for('ABUK', cr['ABUK'], band)[0] == 'ادخل', 'ABUK derives ادخل from its own record')
ok(V.verdict_for('ORHD', cr['ORHD'], band)[0] is None, 'ORHD is refused: its fcf field is the operating cash')
ok(V.verdict_for('EFID', cr['EFID'], band)[0] is None,
   'EFID is refused under the components rule: its note carries rounded billions, not components')

# 8. a stored word the rule does not produce fails the check, unless the record marks it typed
cr2 = json.loads(json.dumps(cr))
words = {c: V.verdict_for(c, cr2[c], band)[0] for c in cr2 if not c.startswith('_')}
why = {c: V.verdict_for(c, cr2[c], band)[1] for c in cr2 if not c.startswith('_')}
bad, typed = V.check(cr2, words, why)
ok(not bad, 'the shipped tree has no unmarked disagreement (%d)' % len(bad))
ok(len(typed) == 3, 'exactly three words are marked typed (%d)' % len(typed))
cr2['ABUK']['verdict'] = {'decision': 'متدخلش'}
bad2, _ = V.check(cr2, words, why)
ok(any(c == 'ABUK' for c, _, _, _ in bad2), 'an unmarked word the rule does not produce fails the check')
cr2['ABUK']['verdict'] = {'decision': 'متدخلش', 'typed': True, 'typed_from': 'test'}
bad3, typed3 = V.check(cr2, words, why)
ok(not any(c == 'ABUK' for c, _, _, _ in bad3) and any(c == 'ABUK' for c, _, _ in typed3),
   'the same word marked typed is reported as typed rather than failed')

print('%d passed, %d failed' % (n[0], n[1]))
sys.exit(0 if n[1] == 0 else 1)
