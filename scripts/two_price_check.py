#!/usr/bin/env python3
"""two_price_check.py [ROOT]

Reports-only reading: pages that show two prices for one stock with no way to tell them apart.

WHY THIS EXISTS (main, 30 December 2026). ORHD's sources line said "سعر السهم 10.45: إغلاق 29 ديسمبر 2026" while the same
page's market block said 10.27 on the 29th. 10.45 was the 26 November close - the price the analysis was computed on -
wearing the session's date. The visible error was the label; the cause was two prices on one page with only one of them
dated. check_card_dates.py reads the card text, so it saw only the page that carried the price in the card; this reads
the sources lines, where the other four carried it.

THE TEST IS EXACT INEQUALITY. THERE IS NO TOLERANCE, and that is said on the output because every other comparison on
this estate has one and the next reader will assume it: the first version of this query compared with 0.011 and missed
MTIE, whose two prices differ by one piastre. Two prices a reader cannot tell apart is the fault, and 0.01 is as
undecidable as 0.42.

A page is CLEAN when it shows one price, or when a differing price is labelled as the accounts price rather than the
latest close.

Exit: always 0. A reading, not a gate.
"""
import glob
import json
import os
import re
import sys

PRICE = re.compile(r'سعر السهم\s*([\d,.]+)')
ANALYSIS = 'سعر الحسابات'


def main(argv):
    root = argv[1] if len(argv) > 1 and not argv[1].startswith('--') else '.'
    pages = sorted(glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pages', '*.json')))
    rows = []
    for f in pages:
        try:
            d = json.load(open(f, encoding='utf8'))
        except Exception:
            continue
        for code, s in (d.get('stocks') or {}).items():
            mp = (s.get('market_price') or {}).get('value')
            if mp is None:
                continue
            for x in (s.get('sources_ar') or []):
                lab = (x or {}).get('label') or ''
                m = PRICE.search(lab)
                if not m:
                    continue
                stated = float(m.group(1).replace(',', ''))
                if stated != float(mp):
                    rows.append((code, mp, stated, ANALYSIS in lab))
    bad = [r for r in rows if not r[3]]
    print('two price check: %d page(s) read, %d show two prices, %d of those undecidable, %d labelled as the accounts '
          'price' % (len(pages), len(rows), len(bad), len(rows) - len(bad)))
    print('  THIS COMPARES EXACT INEQUALITY, THERE IS NO TOLERANCE.')
    for code, mp, stated, ok in rows:
        print('  %-6s market %-10s sources %-10s %s' % (code, mp, stated, 'labelled analysis price' if ok else 'UNDECIDABLE'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
