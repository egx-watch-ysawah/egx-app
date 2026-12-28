#!/usr/bin/env python3
"""Read-only, reports-only: does a page's multiple rest on the base the card holds?

pages_price_check.py establishes that a printed multiple equals the card's price over the base the same sentence
prints. That is arithmetic, not currency: a page printing an EPS the card has since replaced is arithmetically
perfect and out of date, and the check cannot see it because it takes the sentence's own base as given.

This script reports the second comparison and the arithmetic the first one lets through:
  - the printed base against the card's own base (eps.main in studies_rest/studies_rest/pb/CODE.json);
  - the printed multiple against the card's price over its own printed base, at the precision it is printed at.

It never fails a build and never will: the exit code is 0 whether or not anything is found. The counts are the
output. It also does not call anything a pass - "consistent with the base the sentence prints" is what the other
check establishes, and saying more than that is how a number that looked strong hid a hundred stale figures.

    python3 scripts/page_base_check.py .            # report
    python3 scripts/page_base_check.py . --quiet    # the summary lines only
"""
import glob
import json
import os
import re
import sys

BASE_TOL = 0.01   # the printed base may differ from the card's own base by this much before it counts as stale
SHOW = 5          # worst offenders listed per line
# Only the shape that claims the MARKET price: «السعر حوالي 12.4 مرة ربح ... (16.9928)». The other shape, «بيوصل حوالي
# 4.7 مرة ربح السنة (5.65)», is our own assumption multiple, not the price over that base, and reading it as one made
# six pages look like arithmetic faults on 28 December 2026.
MULT = re.compile('\u0627\u0644\u0633\u0639\u0631\\s+\u062d\u0648\u0627\u0644\u064a\\s+([\\d.,]+)\\s+\u0645\u0631\u0629\\s+\u0631\u0628\u062d[^)]{0,40}?\\(([\\d.,]+)\\)')


def num(x):
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return float(str(x).replace(',', ''))
    except Exception:
        return None


def half_digit(lit):
    """Half of the last digit the figure is printed at: the tolerance its own precision allows."""
    lit = str(lit)
    if '.' in lit:
        return 0.5 * 10 ** -len(lit.split('.')[1])
    return 0.5


def scan(root):
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p, encoding='utf-8'))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    rows, no_card_eps, no_price, seen = [], 0, 0, set()
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(p)[:-5]
        c = cards.get(code) or {}
        price = num(c.get('price'))
        e = c.get('eps')
        eps = num(e.get('main')) if isinstance(e, dict) else num(e)
        if not price:
            no_price += 1
        text = json.dumps(json.load(open(p, encoding='utf-8')), ensure_ascii=False)
        for m in MULT.finditer(text):
            pm, pb = num(m.group(1)), num(m.group(2))
            if not (pm and pb):
                continue
            key = (code, m.group(1), m.group(2))
            if key in seen:
                continue
            seen.add(key)
            rows.append(dict(code=code, pm=pm, pb=pb, lit=m.group(1), price=price, eps=eps))
    return rows, no_card_eps, no_price


def main(root, quiet=False):
    rows, _, no_price = scan(root)
    arith, stale, no_eps = [], [], []
    for r in rows:
        if not r['price']:
            continue
        want = r['price'] / r['pb']
        if abs(want - r['pm']) > half_digit(r['lit']) + 1e-9:
            arith.append((abs(want - r['pm']) / r['pm'], r))
        if not r['eps']:
            no_eps.append(r['code'])
            continue
        if abs(r['pb'] - r['eps']) / r['eps'] > BASE_TOL:
            stale.append((abs(r['pb'] - r['eps']) / r['eps'], r))
    codes = len({r['code'] for r in rows})
    print('page bases: %d sentence(s) on %d page(s) print the market multiple with its base' % (len(rows), codes))
    print('consistent with the base the sentence prints: %d' % (len(rows) - len(arith)))
    print('the printed multiple is not the price over its own printed base: %d%s'
          % (len(arith), ' (' + '; '.join('%s %s vs %.2f' % (r['code'], r['lit'], r['price'] / r['pb'])
                                          for _, r in sorted(arith, reverse=True)[:SHOW]) + ')' if arith else ''))
    print('the printed base is not the card\'s base: %d%s'
          % (len(stale), ' (' + '; '.join('%s %s vs %s' % (r['code'], ('%.6g' % r['pb']), ('%.6g' % r['eps']))
                                          for _, r in sorted(stale, reverse=True)[:SHOW]) + ')' if stale else ''))
    print('not compared: %d page(s) print a base the card carries no EPS for, %d page(s) carry no card price'
          % (len(no_eps), no_price))
    if not quiet:
        for label, items in (('multiple against its own base', arith), ('base against the card', stale)):
            for _, r in sorted(items, reverse=True):
                print('  %-6s %s  printed %s  base %s  card base %s' % (label[:6], r['code'], r['lit'],
                                                                       '%.6g' % r['pb'],
                                                                       '%.6g' % r['eps'] if r['eps'] else '-'))
    return 0


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    sys.exit(main(root, quiet='--quiet' in sys.argv))
