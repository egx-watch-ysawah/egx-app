#!/usr/bin/env python3
"""check_headlines.py ROOT [CODE ...]: read-only. For each pb card with a headline "السعر X": X equals the card price (value and printed decimals: at least 2, at most 4, as stored);
position word (جوه/داخل, تحت/أقل, فوق/أعلى) equals the price's position against pb range; the first "بحوالي N%" equals the distance outside the range on that price (same decimals);
price-dependent qualifiers still true (NEAR_PCT). Prints a line per FAIL and a count. Exit 1 on any FAIL. Frozen cards are reported, not failed."""
import json, os, re, sys, glob
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]; only = set(a for a in sys.argv[2:])
NEAR = float(re.search(r'^NEAR_PCT\s*=\s*([\d.]+)', open(os.path.join(root, 'scripts/card_templates.py'), encoding='utf8').read(), re.M).group(1))
FROZEN = set('ADRI AMII IDRE MENA MMAT NHPS SNFC ARAB EASB EOSB GRCA MAAL OCPH PHGC'.split())
def fmt(x):
    s = repr(round(float(x), 4)); real = len(s.split('.')[1]) if '.' in s else 0
    return ('%.' + str(2 if float(x) >= 1 else max(2, min(real, 4))) + 'f') % float(x)
n = fails = 0
for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
    c = os.path.basename(p)[:-5]
    if only and c not in only: continue
    d = json.load(open(p, encoding='utf8')); h = d.get('headline_ar') or ''; m = re.match(r'السعر (\d+(?:\.\d+)?)', h); pr = d.get('price'); rg = d.get('range') or {}
    if not (m and isinstance(pr, (int, float))): continue
    n += 1; bad = []
    if abs(float(m.group(1)) - float(fmt(pr))) > 1e-9: bad.append('price %s != card %s' % (m.group(1), pr))
    elif m.group(1) != fmt(pr): bad.append('price prints %s, stored form %s' % (m.group(1), fmt(pr)))
    if isinstance(rg.get('low'), (int, float)) and isinstance(rg.get('high'), (int, float)):
        lo, hi, b = rg['low'], rg['high'], rg.get('base'); mk = 'below' if pr < lo else 'above' if pr > hi else 'inside'; rest = h[m.end():]
        w = 'inside' if re.search(r'جوه|داخل', rest) else 'below' if re.search(r'تحت|أقل', rest) else 'above' if re.search(r'فوق|أعلى', rest) else None
        if w is not None and w != mk: bad.append('word %s but price %s vs %s..%s is %s' % (w, pr, lo, hi, mk))
        pm = re.search(r'بحوالي (\d+(?:\.\d+)?)%', h)
        if pm and mk != 'inside' and w == mk:
            dec = len(pm.group(1).split('.')[1]) if '.' in pm.group(1) else 0
            x = (Decimal(1) - Decimal(repr(pr)) / Decimal(repr(lo))) * 100 if mk == 'below' else (Decimal(repr(pr)) / Decimal(repr(hi)) - 1) * 100
            if str(x.quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)) != pm.group(1): bad.append('percent %s%% vs computed %.3f' % (pm.group(1), x))
        if b:
            if 'تحت الوسط' in h and not pr < b: bad.append('تحت الوسط but price >= base')
            if 'قريب من الوسط' in h and abs(pr / b - 1) * 100 > NEAR: bad.append('قريب من الوسط but %.1f%% from base' % (abs(pr / b - 1) * 100))
        if 'قريب من الأدنى' in h and abs(pr / lo - 1) * 100 > NEAR: bad.append('قريب من الأدنى but too far')
    if bad:
        if c in FROZEN: print('FROZEN-NOT-FAILED', c, '; '.join(bad)); continue
        fails += 1; print('FAIL', c, '; '.join(bad))
print('checked %d headlines, FAIL %d' % (n, fails)); sys.exit(1 if fails else 0)
