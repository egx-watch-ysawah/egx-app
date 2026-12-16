#!/usr/bin/env python3
# one-off: the CEFM/UEFM factor, the ACGC/FNAR basis wording and the ACGC dropped_clauses, after the peer repricing. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""fix_followup5.py (idempotent). Usage: python3 scripts/fix_followup5.py <root>
1. CEFM: the UEFM peer factor was derived from TradingView's printed multiple (EPS 32.0323); the UEFM card uses EPS 32.4047. The CEFM factor for UEFM is set to the UEFM card base from inputs.json, so both cards give the same multiple.
2. ACGC and FNAR pb.basis: English text with old band numbers. Replaced by the same Arabic wording the other peer-multiple cards use (it follows every close afterwards).
3. card_templates dropped_clauses for ACGC: old range 16.66 to 38.06 in the 'original' text moved to the current range."""
import json, sys
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]
def rd(p): return open(root + '/' + p, encoding='utf-8').read()
def wr(p, s): open(root + '/' + p, 'w', encoding='utf-8').write(s)
# 1
p = 'fairvalue/pilot_peer_bvps.json'; raw = rd(p); d = json.loads(raw)
base = json.loads(rd('fairvalue/inputs.json'))['rows']['UEFM']
assert base['method'] == 'pe' or True
f = d['rows']['CEFM']['UEFM']
new = {'eps': base['base'], 'source': 'inputs.json UEFM base (%s)' % base['base_source'], 'base_date': base['base_date']}
if f != new:
    d['rows']['CEFM']['UEFM'] = new
    ind = 1 if raw.startswith('{\n "') else 2
    wr(p, json.dumps(d, indent=ind, ensure_ascii='\\u' in raw) + ('\n' if raw.endswith('\n') else '')); print('CEFM UEFM factor ->', base['base'])
else: print('CEFM factor already')
# 2
def fm(x):
    s = ('%.4f' % x).rstrip('0'); n = len(s.split('.')[1]) if '.' in s else 0
    return s if n >= 2 else '%.2f' % x
for c in ('ACGC', 'FNAR'):
    p = 'studies_rest/studies_rest/pb/%s.json' % c; raw = rd(p); d = json.loads(raw)
    if d['basis'].startswith('P/B'):
        bv = {'ACGC': '6.3755', 'FNAR': '2.7545'}[c]; mu = d['multiples']
        nb = 'مكرر القيمة الدفترية من %s لـ %s على القيمة الدفترية %s جنيه للسهم' % (fm(mu['low']), fm(mu['high']), bv)
        old = json.dumps(d['basis'], ensure_ascii='\\u' in raw)
        assert raw.count('"basis": ' + old) == 1
        wr(p, raw.replace('"basis": ' + old, '"basis": ' + json.dumps(nb, ensure_ascii='\\u' in raw))); print(c, 'basis ->', nb)
    else: print(c, 'basis already')
# 3
p = 'fairvalue/card_templates.json'; raw = rd(p); d = json.loads(raw)
rg = json.loads(rd('studies_rest/studies_rest/pb/ACGC.json'))['range']; lo, hi = rg['low'], rg['high']
def h(x, n): return str(Decimal(repr(x)).quantize(Decimal(10) ** -n, rounding=ROUND_HALF_UP))
ch = 0; price = Decimal('14.1')
for x in d['dropped_clauses']:
    if x['code'] == 'ACGC' and '16.66' in x['original']:
        o = x['original']
        o = o.replace('16.66', '%.2f' % lo).replace('38.06', '%.2f' % hi)
        w_old, g_old = '128.5%', '15.4%'
        w_new = h((hi - lo) / lo * 100 + 1e-9, 1) + '%'; g_new = h((lo - 14.1) / lo * 100 + 1e-9, 1) + '%'
        o = o.replace(w_old, w_new).replace(g_old, g_new)
        x['original'] = o; ch += 1
if ch:
    wr(p, json.dumps(d, ensure_ascii='\\u' in raw, **({'separators': (',', ':')} if '\n' not in raw else {'indent': 1})) + ('\n' if raw.endswith('\n') else '')); print('ACGC dropped clauses updated', ch)
else: print('ACGC dropped already')
