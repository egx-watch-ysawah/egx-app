#!/usr/bin/env python3
# one-off: the GDWA peer_stats note and the GDWA/NHPS/UTOP source dates in fairvalue/inputs.json. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_leftovers10b.py (idempotent). Usage: python3 scripts/fix_leftovers10b.py <root>
GDWA pb peer_stats.note: the range of the 9-company reference group "من L لـ H مرة" = min / max of the peers and GDWA's own multiple at its current price (price / book), 3 decimals half-up.
fairvalue/inputs.json: GDWA DAPH source date follows the peer date; NHPS OBRI "مسح 26 نوفمبر 2026" -> "إقفال 26 نوفمبر 2026" (same wording as the card); UTOP source in GIHD MAAL NHPS follows the store close of UTOP and its EPS."""
import json, re, sys
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]; MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
def ar(d): return '%d %s %d' % (int(d[8:]), MON[int(d[5:7]) - 1], int(d[:4]))
def q(x, n): return str(Decimal(repr(round(x, 8))).quantize(Decimal(1).scaleb(-n), ROUND_HALF_UP))
def wr(f, d, raw, ind): open(f, 'w', encoding='utf-8').write(json.dumps(d, indent=ind, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else ''))
f = root + '/studies_rest/studies_rest/pb/GDWA.json'; raw = open(f, encoding='utf-8').read(); d = json.loads(raw)
own = d['price'] / json.load(open(root + '/fairvalue/inputs.json', encoding='utf-8'))['rows']['GDWA']['base']; vals = [p['pb'] for p in d['peers']] + [own]
new = re.sub(r'من [\d.]+ لـ ?[\d.]+ مرة', 'من %s لـ%s مرة' % (q(min(vals), 3), q(max(vals), 3)), d['peer_stats']['note'], count=1)
if new != d['peer_stats']['note']: d['peer_stats']['note'] = new; wr(f, d, raw, 2)
idx = json.load(open(root + '/store/index.json', encoding='utf-8'))['rows']
f = root + '/fairvalue/inputs.json'; raw = open(f, encoding='utf-8').read(); j = json.loads(raw)['rows'] if False else json.loads(raw); R = j['rows']
for p in R['GDWA']['peers']:
    s = p.get('source') or ''
    if s.startswith('سعر 26 نوفمبر 2026') and p['date'] != '2026-11-26': p['source'] = s.replace('سعر 26 نوفمبر 2026', 'سعر ' + ar(p['date']), 1)
for c in ('GIHD', 'MAAL', 'NHPS'):
    for p in R[c]['peers']:
        s = p.get('source') or ''
        if p.get('code') == 'OBRI' and 'مسح 26 نوفمبر 2026' in s: p['source'] = s.replace('مسح 26 نوفمبر 2026', 'إقفال 26 نوفمبر 2026')
        if p.get('code') == 'UTOP' and s.startswith('UTOP card close 81.7 (26 Nov)'):
            cl = idx['UTOP']['close']; assert idx['UTOP']['date'] == p['date'] == '2026-12-01'
            p['source'] = 'UTOP card close %s (1 Dec) / statements run-rate EPS 3.8574 = %s' % (q(cl, 1), q(cl / 3.8574, 3))
wr(f, j, raw, 1)
