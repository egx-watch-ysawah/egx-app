#!/usr/bin/env python3
"""test_direction_check.py: the direction word against the marker, pinned on its first real case.

VLMRA on 23 December 2026 printed, on one card:
  headline  «السعر 23.70 أقل من النطاق التقريبي (23.98 إلى 32.02) بحوالي 1.2%.»
  price     24.28, range 23.98 .. 32.02
Every number in that headline is arithmetically consistent with 23.70 and 23.70 was a real close - the sentence is
simply about a card that no longer exists, and the number a reader sees first sits inside the range the sentence
denies. price_check sees two prices in one card; no check looked at the word. This suite is that check's pin.

Constructed states, not the tree: the fault has been fixed on the card, so a suite that read the card would go
green whether or not the check works.
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import direction_check as dc

FAILS = []


def ok(cond, label):
    print(('PASS ' if cond else 'FAIL ') + label)
    if not cond:
        FAILS.append(label)


def tree(cards, rows=None):
    root = tempfile.mkdtemp(prefix='dirchk-')
    os.makedirs(os.path.join(root, 'studies_rest/studies_rest/pb'))
    os.makedirs(os.path.join(root, 'fairvalue'))
    for code, d in cards.items():
        json.dump(d, open(os.path.join(root, 'studies_rest/studies_rest/pb', code + '.json'), 'w', encoding='utf8'),
                  ensure_ascii=False)
    json.dump({'rows': rows or {}}, open(os.path.join(root, 'fairvalue/card_templates.json'), 'w', encoding='utf8'),
              ensure_ascii=False)
    return root


VLMRA_RANGE = {'low': 23.98, 'base': 31.13, 'high': 32.02}
VLMRA_BAD = 'السعر 23.70 أقل من النطاق التقريبي (23.98 إلى 32.02) بحوالي 1.2%.'
VLMRA_GOOD = 'السعر 24.28 جوه النطاق التقريبي (23.98 إلى 32.02)، وقريب من الأدنى.'

# 1. VLMRA as it was: the word disagrees with the card's own price and range.
r = dc.run(tree({'VLMRA': {'code': 'VLMRA', 'price': 24.28, 'range': VLMRA_RANGE, 'headline_ar': VLMRA_BAD}}))
f = r['findings']
ok(len(f) == 1 and f[0]['code'] == 'VLMRA' and f[0]['marker'] == 'inside' and f[0]['words'] == ['below'],
   'VLMRA: a headline saying below over a price inside the range is one finding, named below against inside')

# 2. VLMRA as it is now: the same card with the sentence its template branch renders.
r = dc.run(tree({'VLMRA': {'code': 'VLMRA', 'price': 24.28, 'range': VLMRA_RANGE, 'headline_ar': VLMRA_GOOD}}))
ok(r['findings'] == [] and r['claims'] == 1,
   'VLMRA fixed: inside over a price inside the range is no finding, and the claim was actually read')

# 3. A counterfactual sentence names a range the card is not printing, so it is excluded, not passed.
r = dc.run(tree({'VLMRA': {'code': 'VLMRA', 'price': 24.28, 'range': VLMRA_RANGE,
                           'lines_ar': ['من غير الخصم السعر تحت النطاق: النطاق من غير الخصم 28.2 إلى 37.7.']}}))
ok(r['findings'] == [] and len(r['excluded']) == 1,
   'a counterfactual sentence is counted as excluded, never as a pass')

# 4. A peer's multiple above the range is not this card's price.
r = dc.run(tree({'OCDI': {'code': 'OCDI', 'price': 8.0, 'range': {'low': 6.0, 'base': 7.0, 'high': 9.0},
                         'lines_ar': ['ومصر الجديدة للإسكان 2.36 مرة فوق النطاق.']}}))
ok(r['findings'] == [], 'a peer multiple above the range is not read as the card price sitting above it')

# 5. A card with no range makes no direction claim: it is counted no_range, not passed.
r = dc.run(tree({'ELKA': {'code': 'ELKA', 'price': 1.35, 'range': None,
                          'headline_ar': 'السعر 1.35 أقل من النطاق التقريبي.'}}))
ok(r['findings'] == [] and r['no_range'] == ['ELKA'],
   'a card with no range is counted no_range, not reported clean')

# 6. A sentence that says two directions at once is a finding even when one of them is right.
r = dc.run(tree({'X': {'code': 'X', 'price': 8.0, 'range': {'low': 6.0, 'base': 7.0, 'high': 9.0},
                      'headline_ar': 'السعر 8.0 جوه النطاق، وفوق النطاق في نفس الوقت.'}}))
ok(len(r['findings']) == 1, 'a sentence claiming inside and above at once is one finding')

# 7. Part 2 counts the branches: a row built at a marker the card no longer carries is named.
rows = {'VLMRA': {'code': 'VLMRA', 'marker_at_template': 'below',
                  'fields': {'headline_ar': '{{if:marker=inside}}السعر {price:2} جوه النطاق.{{/if}}'}}}
r = dc.run(tree({'VLMRA': {'code': 'VLMRA', 'price': 24.28, 'range': VLMRA_RANGE, 'headline_ar': VLMRA_GOOD}}, rows))
ok(r['branch_rows'] == 1 and r['branch_sentences'] == 1
   and r['built_at_other_marker'] == [{'code': 'VLMRA', 'built_at': 'below', 'now': 'inside'}],
   'the marker branches are counted and a row built at another marker is named')

print()
if FAILS:
    print('FAILED %d' % len(FAILS))
    sys.exit(1)
print('ALL PASS (7)')
