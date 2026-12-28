#!/usr/bin/env python3
"""price_check.py ROOT [CODE ...] [--verbose]: read-only. Fails when a pb card prints a number that disagrees with
the price on that same card.

It is the generic replacement for per-card assertions: it recomputes every price-derived figure (price claim,
distance outside the card's range, book multiple, book percent, price-against-book percent, earnings multiple,
market cap) from the card's own price, range and bases, and compares it with what the card prints. It also checks
that the headline's position word matches where the price sits, that above_range_pct / below_range_pct agree with
the range, and that the card's price is the store's close on the card's own price_date.

Runs in the after-close build right after the card pass (close_build.yml), so a repricing that moves the price and
leaves a percentage behind fails the build instead of shipping. Exit 1 on any FAIL. --verbose prints every claim.
Stdlib only."""
import json, os, sys, glob, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import price_sync as ps

root = sys.argv[1]
only = set(a for a in sys.argv[2:] if not a.startswith('-'))
VERBOSE = '-v' in sys.argv or '--verbose' in sys.argv
INP = (json.load(open(os.path.join(root, 'fairvalue/inputs.json')))['rows'] or {})
fails, checked, claims_n, notes = [], 0, 0, []
for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
    code = os.path.basename(p)[:-5]
    if only and code not in only: continue
    d = json.load(open(p, encoding='utf8'))
    P = d.get('price')
    if not isinstance(P, (int, float)): continue
    # A withdrawn headline is a fact about one field, not about the card: the lines carry the price and the range and
    # they are what a reader sees when the sentence is gone, so a card with an empty headline is still checked.
    if not isinstance(d.get('lines_ar'), list): continue
    checked += 1
    claims, problems, T = ps.scan(d, INP.get(code))
    claims_n += len(claims)
    bad = []
    for c in claims:
        if c.get('status') == 'ok': continue
        if c.get('status') == 'unverified':  # ps.scan's word for it; printed as unread, which is what it means
            notes.append('%s %s %s (no base on the card)' % (c['field'], c['kind'], c['lit'])); continue
        bad.append('%s %s prints %s, this price gives %s' % (c['field'], c['kind'], c['lit'],
                   ('%.4g' % c['expected']) if c.get('expected') is not None else '?'))
    bad += problems
    # the stored flags must agree with the range and the price
    rg = d.get('range') or {}
    L, H = rg.get('low'), rg.get('high')
    if L and H:
        if P > H:
            want = round((P / H - 1) * 100, 1)
            if d.get('above_range_pct') is not None and abs(d['above_range_pct'] - want) > 0.05: bad.append('above_range_pct %s != %s' % (d.get('above_range_pct'), want))
            if d.get('below_range_pct') is not None: bad.append('below_range_pct %s set on a price above the range' % d.get('below_range_pct'))
        elif P < L:
            want = round((1 - P / L) * 100, 1)
            if d.get('below_range_pct') is not None and abs(d['below_range_pct'] + want) > 0.05: bad.append('below_range_pct %s != -%s' % (d.get('below_range_pct'), want))
    # confidence_ar carries the same distance in prose: it must equal the range the card prints
    ca = d.get('confidence_ar')
    if isinstance(ca, str) and L and H:
        m = re.search(r'(فوق|تحت)\s+النطاق\s+بحوالي\s+([0-9.]+)\s*%', ca)
        if m:
            w = 'فوق' if P > H else 'تحت' if P < L else None
            want = abs(round((P / H - 1) * 100, 1)) if P > H else abs(round((1 - P / L) * 100, 1)) if P < L else None
            if want is None:
                bad.append('confidence_ar %s but the price is inside the range' % m.group(0))
            elif w != m.group(1) or abs(want - float(m.group(2))) > 0.05:
                bad.append('confidence_ar %s != %s النطاق بحوالي %s%%' % (m.group(0), w, want))
    # the card's price must be a real close: the store's bar on the card's own price_date
    sp = os.path.join(root, 'store/%s.json' % code)
    if os.path.exists(sp):
        bars = (json.load(open(sp)).get('bars') or [])
        m = {b[0]: b[4] for b in bars if isinstance(b, list) and len(b) >= 5}
        pd_ = str(d.get('price_date') or '')
        if pd_ in m and abs(m[pd_] - P) > 1e-9: bad.append('price %s is not the store close %s on %s' % (P, m[pd_], pd_))
    if bad:
        fails.append((code, bad))
        print('FAIL', code, '; '.join(bad[:6]))
    elif VERBOSE:
        print('ok  ', code, len(claims), 'price-derived numbers')
for n in notes: print('INFO unread:', n)
print('checked %d cards, %d price-derived numbers, FAIL %d, unread %d' % (checked, claims_n, len(fails), len(notes)))
sys.exit(1 if fails else 0)
