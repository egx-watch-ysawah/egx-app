#!/usr/bin/env python3
"""test_page_price_vs_slim.py: the page-price gate must not cry wolf on a currency conversion, and must still catch a
stale price.

Two cases on a throwaway tree:
 1. EGSA's shape: a sentence converts a dollar profit into pounds and prints the exchange rate after «على سعر» — 57.58
    مليون دولار, يعني حوالي 2,994 مليون جنيه على سعر 52.0 — while the share price in the same sentence is 8.94, which is
    the slim price. The gate must report no disagreement. It used to read 52.0 as a share price and fail a correct page.
 2. A page that prints «السعر 11.37» against a slim price of 11.29 must still fail, so the exemption above cannot be a
    hole a stale price hides in.

Usage: python3 test_page_price_vs_slim.py   (exit 0 pass, 1 fail)
"""
import json, os, shutil, sys, tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
import page_price_vs_slim as G  # noqa: E402


def tree(code, summary, slim_price):
    root = tempfile.mkdtemp(prefix='ppvs-')
    os.makedirs(os.path.join(root, 'fairvalue'))
    os.makedirs(os.path.join(root, 'studies_rest/studies_rest/pages'))
    json.dump({'rows': {code: {'code': code, 'price': slim_price}}},
              open(os.path.join(root, 'fairvalue/ranges_slim.json'), 'w', encoding='utf8'), ensure_ascii=False)
    json.dump({'stocks': {code: {'code': code, 'fin_summary_ar': summary}}},
              open(os.path.join(root, 'studies_rest/studies_rest/pages/%s.json' % code), 'w', encoding='utf8'), ensure_ascii=False)
    return root


def run(root):
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = G.main(root, quiet=True)
    shutil.rmtree(root, ignore_errors=True)
    return rc, buf.getvalue()


EGSA = ('الشركة كسبت 57.58 مليون دولار في آخر 12 شهر، يعني حوالي 2,994 مليون جنيه على سعر 52.0، وربح السهم 1.4216 جنيه. '
        'السعر 8.94 يعني حوالي 6.29 مرة الأرباح.')
STALE = 'السعر 11.37 أقل من النطاق التقريبي، والفرق واضح.'

fails = []
rc, out = run(tree('EGSA', EGSA, 8.94))
if rc != 0:
    fails.append('a currency conversion was read as a share price (exit %d): %s' % (rc, out.strip()[:200]))
else:
    print('ok: EGSA conversion sentence is not a price claim, exit 0')

rc, out = run(tree('AMOC', STALE, 11.29))
if rc == 0:
    fails.append('a stale price 11.37 against a slim 11.29 passed the gate')
else:
    print('ok: a stale price still fails the gate, exit 1')

if fails:
    print('FAIL ' + '\nFAIL '.join(fails))
    sys.exit(1)
print('PASS page_price_vs_slim: conversion exempt, stale price caught')
