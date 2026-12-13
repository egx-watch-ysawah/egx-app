#!/usr/bin/env python3
"""Tests for band_guard_below: the guard fires, it stops at its multiple, and the card and slim follow.

Run: python3 test_band_guard_below.py

A guard nobody has seen fire is the thing this repo has spent a week removing, so this test does not assert that the
guard exists - it builds a row past the multiple, runs the guard, and asserts the row loses its band, the card loses
its band and the slim loses its band. It then builds a row just under the multiple and asserts nothing is touched,
which is the half that proves the multiple is a threshold and not an always-on rule.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
bad = 0


def t(name, ok, x=None):
    global bad
    print(('PASS ' if ok else 'FAIL ') + name, '' if ok else repr(x))
    bad += 0 if ok else 1


def tree(ratio):
    """A one-stock tree: a row with a band, a card printing it, a slim row drawing it, and a store close."""
    R = tempfile.mkdtemp(prefix='bandguard-')
    for d in ('scripts',):
        shutil.copytree(os.path.join(HERE, d), os.path.join(R, d), ignore=shutil.ignore_patterns('__pycache__'))
    os.makedirs(os.path.join(R, 'fairvalue'))
    os.makedirs(os.path.join(R, 'store'))
    os.makedirs(os.path.join(R, 'studies_rest/studies_rest/pb'))
    os.makedirs(os.path.join(R, 'studies_rest/studies_rest/pages'))
    price = 10.0
    low, base, high = round(price * ratio, 2), round(price * ratio * 1.4, 2), round(price * ratio * 1.9, 2)
    rows = {'TEST': {'code': 'TEST', 'computed': True, 'method': 'pb', 'base': 4.0, 'base_date': '2026-11-26',
                     'mult': {'low': 1.6, 'base': 1.8, 'high': 1.94}, 'mult_date': '2026-12-10', 'dp': 2,
                     'range': {'low': low, 'base': base, 'high': high}, 'width_pct': 18.0,
                     'price': price, 'price_date': '2026-12-10', 'marker': 'below', 'gap_pct': -60.0,
                     'band_kind': 'formula'}}
    json.dump({'schema': 2, 'rows': rows}, open(os.path.join(R, 'fairvalue/ranges.json'), 'w'), ensure_ascii=False)
    slim = {'schema': 2, 'rows': {'TEST': {'code': 'TEST', 'status': 'range',
                                           'range': {'low': low, 'base': base, 'high': high}, 'width_pct': 18.0,
                                           'price': price, 'price_date': '2026-12-10', 'price_marker': 'below'}}}
    json.dump(slim, open(os.path.join(R, 'fairvalue/ranges_slim.json'), 'w'), ensure_ascii=False)
    json.dump({'code': 'TEST', 'as_of': '2026-12-10', 'bars': [['2026-12-10', price, price, price, price, 1000]]},
              open(os.path.join(R, 'store/TEST.json'), 'w'), ensure_ascii=False)
    json.dump({'code': 'TEST', 'status': 'range', 'price': price, 'price_date': '2026-12-10',
               'range': {'low': low, 'base': base, 'high': high}, 'price_marker': 'below', 'below_range_pct': -60.0,
               'confidence_level': 'weak', 'headline_ar': 'السعر %.2f تحت النطاق التقريبي (%.2f لـ %.2f) بحوالي 60.0%%.' % (price, low, high),
               'lines_ar': ['حساسية: النطاق 1.0 / 2.0 / 3.0 على أساس تاني.']},
              open(os.path.join(R, 'studies_rest/studies_rest/pb/TEST.json'), 'w'), ensure_ascii=False)
    json.dump({'version': 'TEST-v1', 'stocks': {'TEST': {'code': 'TEST', 'fin_summary_ar': 'السعر %.2f في السوق.' % price}}},
              open(os.path.join(R, 'studies_rest/studies_rest/pages/TEST.json'), 'w'), ensure_ascii=False)
    return R


def run(R, *a):
    r = subprocess.run([sys.executable] + list(a), capture_output=True, text=True, cwd=R)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def card(R):
    return json.load(open(os.path.join(R, 'studies_rest/studies_rest/pb/TEST.json')))


# --- the guard fires past its multiple ---------------------------------------------------------------------------
R = tree(8.2)
rc, out = run(R, 'scripts/band_guard_below.py', R)
t('a row at 8.2x is reported before anything is written', 'WOULD WITHHOLD' in out and 'TEST' in out, out)
t('the report leaves the row alone', json.load(open(os.path.join(R, 'fairvalue/ranges.json')))['rows']['TEST']['range'] is not None)
rc, out = run(R, 'scripts/band_guard_below.py', R, '--write')
row = json.load(open(os.path.join(R, 'fairvalue/ranges.json')))['rows']['TEST']
t('the row loses its band', row['range'] is None and row['computed'] is False and row['band_kind'] == 'none', row.get('range'))
t('the row carries the reason the reader will see', row.get('reason') == 'band_far_below_price', row.get('reason'))
t('the row keeps the arithmetic as the record', row.get('base') == 4.0 and isinstance(row.get('mult'), dict))
rc, out = run(R, 'scripts/range_withdraw.py', R)
c = card(R)
t('the card loses its band', c.get('range') is None and c.get('status') == 'no_range', c.get('status'))
t('the card headline stops claiming a band', 'مفيش نطاق' in (c.get('headline_ar') or ''), c.get('headline_ar'))
t('the card reason names the three-times rule', '3 مرات' in (c.get('no_range_reason_ar') or ''), c.get('no_range_reason_ar'))
rc, out = run(R, 'scripts/slim_regen.py', R)
s = json.load(open(os.path.join(R, 'fairvalue/ranges_slim.json')))['rows']['TEST']
t('the slim loses its band too, so the header and list cannot draw it', s.get('range') is None and s.get('status') == 'no_range', s.get('range'))
rc, out = run(R, 'scripts/band_guard_below.py', R, '--write')
t('a second run changes nothing', json.load(open(os.path.join(R, 'fairvalue/ranges.json')))['rows']['TEST']['reason'] == 'band_far_below_price')
shutil.rmtree(R, ignore_errors=True)

# --- and it stops at its multiple --------------------------------------------------------------------------------
R = tree(2.8)
rc, out = run(R, 'scripts/band_guard_below.py', R, '--write')
row = json.load(open(os.path.join(R, 'fairvalue/ranges.json')))['rows']['TEST']
t('a row at 2.8x keeps its band', isinstance(row.get('range'), dict) and row.get('reason') is None, row.get('range'))
rc, out = run(R, 'scripts/range_withdraw.py', R)
c = card(R)
t('and its card still prints the band', isinstance(c.get('range'), dict) and c.get('status') == 'range', c.get('status'))
shutil.rmtree(R, ignore_errors=True)

# --- a row with no price of its own is judged on its card's price, and the row says so ---------------------------
# NAHO on 13 December 2026: the row carried a band and no price, the card carried both, so the app hid the band and the
# row still asserted one - and the closed-card path prints the card's stored headline, band included. The guard has to
# reach that row, and it has to leave a trace of the number it judged.
R = tree(3.5)
rows = json.load(open(os.path.join(R, 'fairvalue/ranges.json')))['rows']
rows['TEST']['price'] = None
rows['TEST']['price_date'] = None
json.dump({'schema': 2, 'rows': rows}, open(os.path.join(R, 'fairvalue/ranges.json'), 'w'), ensure_ascii=False)
os.remove(os.path.join(R, 'store/TEST.json'))  # no store close either: the card is the only price left in the tree
rc, out = run(R, 'scripts/band_guard_below.py', R, '--write')
row = json.load(open(os.path.join(R, 'fairvalue/ranges.json')))['rows']['TEST']
t('a row with no price of its own is judged on its card price', row['range'] is None and row.get('reason') == 'band_far_below_price', row.get('reason'))
t('and the row records the price it judged', row.get('guard_price') == 10.0, row.get('guard_price'))
t('and where that price came from', 'pb/TEST.json' in str(row.get('guard_price_source')), row.get('guard_price_source'))
t('and the date that price carries', row.get('guard_price_date') == '2026-12-10', row.get('guard_price_date'))
os.remove(os.path.join(R, 'studies_rest/studies_rest/pb/TEST.json'))
rc, out = run(R, 'scripts/band_guard_below.py', R, '--write')
t('a row with no price anywhere is left alone, not crashed on', rc == 0 and 'WOULD WITHHOLD' not in out and 'WITHHELD' not in out, out)
shutil.rmtree(R, ignore_errors=True)

print('FAILED %d' % bad if bad else 'ALL PASS')
sys.exit(1 if bad else 0)
