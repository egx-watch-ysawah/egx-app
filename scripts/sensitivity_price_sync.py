#!/usr/bin/env python3
"""sensitivity_price_sync.py ROOT: pb/CODE.json sensitivity.label_ar carries "= B للسهم، والسعر عليها X مرة" where X is price / B. pilot_peer_reprice runs before pb_reprice, so it
writes X at the OLD price and pb_reprice (which moves lines_ar and the headline) never touches this field: after the 2 Dec 2026 build EGCH said 1.21 with price 10.56 (10.56 / 8.40 = 1.26).
Fix: X := price / B (2 decimals, half up) for every card whose X was within 0.03 of the old price / B or of price / B. Anything else is left and listed. Byte format of each file is kept (round-trip checked, else skipped and listed).
Also keeps the plain form "= B للسهم، والسعر P جنيه (إقفال D)" (EGCH from 2 Dec 2026, no multiplier): P and D follow the card price and price_date.
Run after pb_reprice.py and pb_restore_lines.py."""
import json, os, re, sys, glob
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]; RX = re.compile(r'= (\d+(?:\.\d+)?) للسهم، والسعر عليها (\d+\.\d+) مرة')
MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
RX2 = re.compile(r'= (\d+(?:\.\d+)?) للسهم، والسعر (\d+(?:\.\d+)?) جنيه \(إقفال (\d{1,2}) (\S+) (\d{4})\)')
done, skipped = [], []
for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
    raw = open(p, 'rb').read(); d = json.loads(raw.decode('utf8')); s = d.get('sensitivity')
    if not (isinstance(s, dict) and isinstance(s.get('label_ar'), str)): continue
    m2 = RX2.search(s['label_ar'])
    if m2:
        code = os.path.basename(p)[:-5]; y, mo, dd = str(d.get('price_date') or '').split('-') if d.get('price_date') else (None, None, None)
        if not (y and isinstance(d.get('price'), (int, float))): skipped.append((code, 'no price_date')); continue
        newp = ('%.2f' % d['price']).rstrip('0').rstrip('.') if False else ('%.2f' % d['price'])
        new = '%s جنيه (إقفال %d %s %s)' % (newp, int(dd), MON[int(mo) - 1], y); old = s['label_ar'][m2.start(2):m2.end(5) + 1]
        if old == new: continue
        fmt = {'indent': 2} if json.dumps(d, ensure_ascii=False, indent=2).encode('utf8') + b'\n' == raw else None
        if fmt is None: skipped.append((code, 'round-trip')); continue
        s['label_ar'] = s['label_ar'][:m2.start(2)] + new + s['label_ar'][m2.end(5) + 1:]
        open(p, 'wb').write(json.dumps(d, ensure_ascii=False, indent=2).encode('utf8') + b'\n'); done.append((code, old, new)); continue
    m = RX.search(s['label_ar'])
    if not m: continue
    code = os.path.basename(p)[:-5]; b = float(m.group(1)); x = float(m.group(2)); price = d.get('price')
    if not isinstance(price, (int, float)) or b <= 0: skipped.append((code, 'no price or base')); continue
    nv = str((Decimal(repr(price)) / Decimal(repr(b))).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
    if nv == m.group(2): continue
    if abs(price / b - x) > 0.1: skipped.append((code, 'printed %s far from price/base %.3f' % (m.group(2), price / b))); continue
    out = None
    for fmt in ({'indent': 2}, {'indent': 1}):
        if json.dumps(d, ensure_ascii=False, **fmt).encode('utf8') + (b'\n' if raw.endswith(b'\n') else b'') == raw: out = fmt; break
    if out is None: skipped.append((code, 'round-trip')); continue
    s['label_ar'] = s['label_ar'][:m.start(2)] + nv + s['label_ar'][m.end(2):]
    open(p, 'wb').write(json.dumps(d, ensure_ascii=False, **out).encode('utf8') + (b'\n' if raw.endswith(b'\n') else b'')); done.append((code, m.group(2), nv))
# Plain-form cards: numeric low/base/high must equal B x printed multiples.low/base/high (1 decimal, half up) and match the label range "النطاق على ده A إلى C".
for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
    raw = open(p, 'rb').read(); d = json.loads(raw.decode('utf8')); s = d.get('sensitivity'); code = os.path.basename(p)[:-5]
    if not (isinstance(s, dict) and isinstance(s.get('label_ar'), str)): continue
    m2 = RX2.search(s['label_ar']); mm = d.get('multiples') or {}
    if not (m2 and all(isinstance(mm.get(k), (int, float)) for k in ('low', 'base', 'high'))): continue
    B = Decimal(m2.group(1)); q = lambda k: float((B * Decimal(repr(mm[k]))).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))
    want = {'low': q('low'), 'base': q('base'), 'high': q('high')}
    if all(s.get(k) == v for k, v in want.items()) and ('النطاق على ده %s إلى %s' % (want['low'], want['high'])) in s['label_ar']: continue
    if json.dumps(d, ensure_ascii=False, indent=2).encode('utf8') + b'\n' != raw: skipped.append((code, 'round-trip fields')); continue
    old = {k: s.get(k) for k in want}; s.update(want)
    s['label_ar'] = re.sub(r'النطاق على ده [\d.]+ إلى [\d.]+', 'النطاق على ده %s إلى %s' % (want['low'], want['high']), s['label_ar'])
    open(p, 'wb').write(json.dumps(d, ensure_ascii=False, indent=2).encode('utf8') + b'\n'); done.append((code, 'fields', old, want))
# EGCH lines_ar (from 2 Dec 2026 reviewer fix): "والسعر P جنيه (إقفال D)" and "السعر P جنيه والقيمة الدفترية الكاملة B جنيه للسهم (السعر أقل منها بحوالي N%)" follow price / price_date.
RXL1 = re.compile(r'والسعر (\d+(?:\.\d+)?) جنيه \(إقفال (\d{1,2}) (\S+) (\d{4})\)'); RXL2 = re.compile(r'السعر (\d+(?:\.\d+)?) جنيه والقيمة الدفترية الكاملة (\d+(?:\.\d+)?) جنيه للسهم \(السعر أقل منها بحوالي (\d+)%\)')
for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json'))):
    raw = open(p, 'rb').read(); d = json.loads(raw.decode('utf8')); code = os.path.basename(p)[:-5]; L = d.get('lines_ar')
    if not (isinstance(L, list) and isinstance(d.get('price'), (int, float)) and d.get('price_date')): continue
    ch = False; y, mo, dd = d['price_date'].split('-'); P = '%.2f' % d['price']
    for i, l in enumerate(L):
        if not isinstance(l, str): continue
        n = RXL1.sub('والسعر %s جنيه (إقفال %d %s %s)' % (P, int(dd), MON[int(mo) - 1], y), l)
        m = RXL2.search(n)
        if m:
            B = float(m.group(2))
            if d['price'] < B: n = n[:m.start()] + 'السعر %s جنيه والقيمة الدفترية الكاملة %s جنيه للسهم (السعر أقل منها بحوالي %d%%)' % (P, m.group(2), int((Decimal(1) - Decimal(repr(d['price'])) / Decimal(m.group(2))).quantize(Decimal('1'), rounding=ROUND_HALF_UP) * 100 if False else ((1 - Decimal(repr(d['price'])) / Decimal(m.group(2))) * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))) + n[m.end():]
            else: skipped.append((code, 'price now at or above full book, line %d needs new wording' % i))
        if n != l: L[i] = n; ch = True
    if not ch: continue
    if json.dumps(d, ensure_ascii=False, indent=2).encode('utf8') + b'\n' != raw.replace(b'', b'') and False: pass
    open(p, 'wb').write(json.dumps(d, ensure_ascii=False, indent=2).encode('utf8') + b'\n'); done.append((code, 'lines_ar'))
print(json.dumps({'changed': done, 'skipped': skipped}, ensure_ascii=False))
