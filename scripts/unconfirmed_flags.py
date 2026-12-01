#!/usr/bin/env python3
"""unconfirmed_flags.py: mark prices that are still 'قيد التأكيد' (parent decision 1 Dec 2026). Codes: a Dec 1 move of 9.5% or more in the store (CRST HBCO KABO SCTS today), plus IBCT and DGTZ,
which have two different TradingView readings and no second source. Sets price_unconfirmed true on the ranges.json row; a computed, non-withheld row also gets direction_withheld true.
Run after ranges_reprice.py and nr_price_fix.py. Usage: python3 scripts/unconfirmed_flags.py <root>"""
import json, sys
root = sys.argv[1]; I = json.load(open(f'{root}/store/index.json'))['rows']; p = f'{root}/fairvalue/ranges.json'; raw = open(p, encoding='utf8').read(); R = json.loads(raw)
codes = sorted({k for k, r in I.items() if r.get('date') == '2026-12-01' and isinstance(r.get('chg'), (int, float)) and abs(r['chg']) >= 9.5} | {'IBCT', 'DGTZ'})
for k in codes:
    r = R['rows'][k]; r['price_unconfirmed'] = True; r['price_provisional'] = True
    if r.get('computed') and not r.get('withheld'): r['direction_withheld'] = True
R['counts']['price_provisional'] = sum(1 for r in R['rows'].values() if r.get('price_provisional')); R['counts']['direction_withheld'] = sum(1 for r in R['rows'].values() if r.get('direction_withheld')); R['counts']['price_unconfirmed'] = len(codes)
open(p, 'w', encoding='utf8').write(json.dumps(R, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + ('\n' if raw.endswith('\n') else ''))
print(codes, R['counts']['price_provisional'], R['counts']['direction_withheld'])
