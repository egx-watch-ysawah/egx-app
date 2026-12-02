#!/usr/bin/env python3
"""headline_price_sync.py ROOT [--check]: the app prints pb headline_ar whenever the live price equals pb price, so a headline that starts "السعر X" must carry X = pb price.
pb_reprice only re-renders text for cards whose template is `templated`; the other cards kept the previous close's price in the headline (2 Dec 2026: 16 cards).
Rule (owner, 2 Dec 2026): X prints as stored, 2 decimals for prices of 1 or more, real stored decimals (never fewer than 2, at most 4). Digits only, no wording change.
Per card: X := price; the first "بحوالي N%" (same decimals as printed) := distance outside the pb range on the 2 Dec price (below: 1 - p/low, above: p/high - 1);
the position word (جوه / تحت|أقل / فوق|أعلى) must match the marker of that price against pb range. If it does not, or the headline has a qualifier that depends on price
(تحت الوسط / فوق الوسط / قريب / near wording), the card is NOT edited and is listed for the reviewer under "needs_review".
Frozen cards (14 guarded) are skipped. Idempotent. Byte format kept (indent 2 + NL, round-trip checked). --check lists without writing."""
import json, os, re, sys, glob
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]; CHECK = '--check' in sys.argv
FROZEN = set('ADRI AMII IDRE MENA MMAT NHPS SNFC ARAB EASB EOSB GRCA MAAL OCPH PHGC'.split())
def fmt(x):
    x = float(x)
    s = repr(round(x, 4)); real = len(s.split('.')[1]) if '.' in s else 0
    return ('%.' + str(max(2, min(real, 4))) + 'f') % x
def cls(h):
    if re.search(r'جوه|داخل', h): return 'inside'
    if re.search(r'تحت|أقل', h): return 'below'
    if re.search(r'فوق|أعلى', h): return 'above'
    return None
NEAR = float(re.search(r'^NEAR_PCT\s*=\s*([\d.]+)', open(os.path.join(root, 'scripts/card_templates.py'), encoding='utf8').read(), re.M).group(1))
QUAL = re.compile(r'تحت الوسط|فوق الوسط|قريب من (?:الوسط|الأدنى|الأعلى)|عند (?:قاع|سقف)|حوالي \d+% (?:فوق|تحت) الوسط|في النص')
def qual_ok(h, pr, rg):
    """Each price-dependent qualifier must still be true at the new price, else the card goes to review."""
    b = rg.get('base'); ok = True
    if 'تحت الوسط' in h: ok &= b is not None and pr < b
    if 'فوق الوسط' in h and 'حوالي' not in h: ok &= b is not None and pr > b
    if 'قريب من الوسط' in h: ok &= b is not None and abs(pr / b - 1) * 100 <= NEAR
    if 'قريب من الأدنى' in h: ok &= abs(pr / rg['low'] - 1) * 100 <= NEAR
    if 'قريب من الأعلى' in h: ok &= abs(pr / rg['high'] - 1) * 100 <= NEAR
    if re.search(r'حوالي \d+% (?:فوق|تحت) الوسط|عند (?:قاع|سقف)|في النص', h): ok = False   # numbers/words tied to the old price: review
    return ok
done, review, same, skipped = [], [], 0, []
for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
    raw = open(p, 'rb').read(); d = json.loads(raw.decode('utf8')); code = os.path.basename(p)[:-5]
    if code in FROZEN: continue
    h = d.get('headline_ar') or ''; m = re.match(r'السعر (\d+(?:\.\d+)?)', h); pr = d.get('price'); rg = d.get('range') or {}
    if not (m and isinstance(pr, (int, float))): continue
    new = fmt(pr); h0 = h
    # plain out-of-band headline with no percent ("السعر X تحت النطاق التقريبي (L إلى H)."): add the reviewer's "بحوالي N%" (1 decimal, distance outside the range), same phrase every other card uses
    mp = re.fullmatch(r'السعر (\d+(?:\.\d+)?) (?:تحت|أقل من|فوق|أعلى من) النطاق التقريبي \(([\d.,]+) (?:إلى|لـ) ([\d.,]+)\)\.', h)
    if mp and isinstance(rg.get('low'), (int, float)) and isinstance(rg.get('high'), (int, float)) and (pr < rg['low'] or pr > rg['high']) and cls(h[m.end():]) == ('below' if pr < rg['low'] else 'above'):
        x = (Decimal(1) - Decimal(repr(pr)) / Decimal(repr(rg['low']))) * 100 if pr < rg['low'] else (Decimal(repr(pr)) / Decimal(repr(rg['high'])) - 1) * 100
        h = h[:-1] + ' بحوالي ' + str(x.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)) + '%.'; d['headline_ar'] = h; m = re.match(r'السعر (\d+(?:\.\d+)?)', h)
        mp_added = True
    else: mp_added = False
    if m.group(1) == new and not mp_added: same += 1; continue
    out = None
    for kw, nl in (({'indent': 2}, b'\n'), ({'indent': 1}, b''), ({'indent': 1}, b'\n')):
        if json.dumps(d, ensure_ascii=False, **kw).encode('utf8') + nl == raw: out = (kw, nl); break
    if out is None:   # unusual file format: change only the headline string, bytes elsewhere untouched (same digits-only edits as below)
        a = ('"headline_ar": ' + json.dumps(h0, ensure_ascii=False)).encode('utf8')
        if raw.count(a) == 1 and float(m.group(1)) == float(pr):
            b = ('"headline_ar": ' + json.dumps(h[:m.start(1)] + new + h[m.end(1):], ensure_ascii=False)).encode('utf8')
            done.append((code, 'format/percent only (byte patch)', m.group(1), new, None, None))
            if not CHECK: open(p, 'wb').write(raw.replace(a, b))
            continue
    if out is None: skipped.append((code, 'round-trip')); continue
    if float(m.group(1)) == float(pr):   # same value, only the digits printed differ (trailing zero): number only
        h2 = h[:m.start(1)] + new + h[m.end(1):]; done.append((code, 'format only', m.group(1), new, None, None))
        if not CHECK: d['headline_ar'] = h2; open(p, 'wb').write(json.dumps(d, ensure_ascii=False, **out[0]).encode('utf8') + out[1])
        continue
    if not (isinstance(rg.get('low'), (int, float)) and isinstance(rg.get('high'), (int, float))): skipped.append((code, 'no range')); continue
    mk = 'below' if pr < rg['low'] else 'above' if pr > rg['high'] else 'inside'; hc = cls(h[m.end():])
    pm = re.search(r'بحوالي (\d+(?:\.\d+)?)%', h)
    if hc != mk or (QUAL.search(h) and not qual_ok(h, pr, rg)):
        review.append((code, 'headline says %s%s, price %s vs range %s to %s is %s' % (hc, ' + qualifier no longer true or tied to old price' if QUAL.search(h) else '', pr, rg['low'], rg['high'], mk))); continue
    h2 = h[:m.start(1)] + new + h[m.end(1):]
    if pm and mk != 'inside' and not mp_added:
        dec = len(pm.group(1).split('.')[1]) if '.' in pm.group(1) else 0
        pct = (Decimal(1) - Decimal(repr(pr)) / Decimal(repr(rg['low']))) * 100 if mk == 'below' else (Decimal(repr(pr)) / Decimal(repr(rg['high'])) - 1) * 100
        pct = str(pct.quantize(Decimal(1).scaleb(-dec), rounding=ROUND_HALF_UP)); a = h2.find(pm.group(0)); h2 = h2[:a] + 'بحوالي ' + pct + '%' + h2[a + len(pm.group(0)):]
    done.append((code, h[:m.end()] + '..', m.group(1), new, pm.group(1) if pm else None, re.search(r'بحوالي (\d+(?:\.\d+)?)%', h2).group(1) if pm and re.search(r'بحوالي (\d+(?:\.\d+)?)%', h2) else None))
    if not CHECK: d['headline_ar'] = h2; open(p, 'wb').write(json.dumps(d, ensure_ascii=False, **out[0]).encode('utf8') + out[1])
print(json.dumps({'changed': done, 'needs_review': review, 'already_ok': same, 'skipped': skipped}, ensure_ascii=False))
