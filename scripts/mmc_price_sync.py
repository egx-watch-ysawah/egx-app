#!/usr/bin/env python3
"""mmc_price_sync.py ROOT [--check]: the closed-card price in fairvalue/market_multiple_cards.json follows the card.

WHY. The closed-card block a reader sees when a stock's store is behind is rendered by ui2026/ClosedValuation.tsx,
which takes its price from this file (display.close) and not from the pb card - useClosedCard() reads
fairvalue/market_multiple_cards.json. So when a restatement moved EASB's 2026-12-16 close from 5.47 to 4.376 the card,
the store and the page were corrected and this file was not, and the served page printed «5.47، إقفال 16/12 (قيد
التأكيد)» beside a price of 4.38: the retracted number, marked as pending confirmation, which reads as care and is not.

The rule is the same one the pages needed: a restatement is not finished when the store is restated, it is done when
every surface that printed the old units prints the new ones. This pass is that surface for the closed card.

Per row whose card carries a numeric price: display.close, display.close_date and display.price_date are set from the
card's own price and price_date. A row whose card has no numeric price is left alone and listed, because a missing card
is not a reason to invent a price. --check lists without writing. Idempotent.
Usage: python3 scripts/mmc_price_sync.py <root> [--check]"""
import glob, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
CHECK = '--check' in sys.argv
PATH = os.path.join(ROOT, 'fairvalue/market_multiple_cards.json')
raw = open(PATH, 'rb').read()
J = json.loads(raw.decode('utf8'))
rows = J.get('rows') or {}
moved, skipped = [], []
for code, r in sorted(rows.items()):
    if not isinstance(r, dict):
        continue
    p = os.path.join(ROOT, 'studies_rest/studies_rest/pb/%s.json' % code)
    if not os.path.exists(p):
        skipped.append((code, 'no card'))
        continue
    try:
        d = json.load(open(p, encoding='utf8'))
    except Exception:
        skipped.append((code, 'card unreadable'))
        continue
    price = d.get('price')
    date = d.get('price_date') or d.get('as_of')
    if not isinstance(price, (int, float)) or not date:
        skipped.append((code, 'card carries no numeric price'))
        continue
    disp = r.get('display')
    if not isinstance(disp, dict):
        skipped.append((code, 'no display block'))
        continue
    before = (disp.get('close'), disp.get('close_date'), disp.get('price_date'))
    if before[0] == price and str(before[1]) == str(date) and str(before[2]) == str(date):
        continue
    moved.append((code, before[0], price, before[1], date))
    if not CHECK:
        disp['close'] = price
        disp['close_date'] = date
        disp['price_date'] = date
if moved and not CHECK:
    open(PATH, 'wb').write((json.dumps(J, ensure_ascii=False, indent=1) + '\n').encode('utf8'))
print('closed-card prices: %d rows, %d %s, %d left alone' % (len(rows), len(moved), 'would move' if CHECK else 'moved', len(skipped)))
for code, old, new, od, nd in moved:
    print('  %-6s %s -> %s   (%s -> %s)' % (code, old, new, od, nd))
for code, why in skipped:
    print('  LEFT %-6s %s' % (code, why))
# --check is the GATE, not a dry run: a closed card whose price disagrees with its card fails, so the surface cannot go
# quiet again. The sync repairs; this reports. A repair that hides a disagreement is better than a stale field and worse
# than a check that fails, because the next surface somebody adds will need somebody to notice it exists.
if CHECK and moved:
    sys.exit(1)
