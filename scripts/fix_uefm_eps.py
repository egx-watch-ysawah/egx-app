#!/usr/bin/env python3
# one-off: the UEFM coverage-group sentence rewritten on the card base 32.4047 instead of the June annual 32.0367. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_uefm_eps.py: UEFM coverage-group sensitivity sentence was printed on EPS 32.0367 (June annual) while the card base is 32.4047 (12 months).
Rewrites it on the card base: 8.9 x 32.4047 = 288.40 and 20.0 x 32.4047 = 648.09. Static multiples, so no engine rule is needed. Idempotent.
Usage: python3 scripts/fix_uefm_eps.py <root>"""
import sys
root = sys.argv[1]
OLD = 'النطاق يبقى 285.13 لـ 640.74'; NEW = 'النطاق يبقى %.2f لـ %.2f' % (8.9 * 32.4047, 20.0 * 32.4047)
for rel in ('studies_rest/studies_rest/pb/UEFM.json', 'fairvalue/card_templates.json'):
    p = root + '/' + rel; raw = open(p, encoding='utf-8').read(); n = raw.count(OLD)
    assert n <= 1, (rel, n)
    if n: open(p, 'w', encoding='utf-8').write(raw.replace(OLD, NEW)); print('changed', rel, NEW)
    else: print('already', rel)
