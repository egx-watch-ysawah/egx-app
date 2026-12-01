#!/usr/bin/env python3
"""unconfirmed_flags.py: mark prices that are still 'قيد التأكيد' (parent decision 1 Dec 2026). Codes: a move of 9.5% or more on the session date in the store, plus IBCT and DGTZ, which have two different TradingView readings and no second source.
Sets price_unconfirmed true on the ranges.json row (the number itself is doubtful, whatever the source); a computed, non-withheld row also gets direction_withheld true.
price_provisional is NOT set here: TradingView closes after 15:30 Cairo are final (final_close_rule.py), so only the price_unconfirmed label ("قيد التأكيد") shows.
Run after ranges_reprice.py and nr_price_fix.py. Usage: python3 scripts/unconfirmed_flags.py <root> [SESSION_DATE, default the newest store date]"""
import json, sys
root = sys.argv[1]; I = json.load(open(f'{root}/store/index.json'))['rows']; SESS = sys.argv[2] if len(sys.argv) > 2 else max(r.get('date') or '' for r in I.values()); p = f'{root}/fairvalue/ranges.json'; raw = open(p, encoding='utf8').read(); R = json.loads(raw)
codes = sorted({k for k, r in I.items() if r.get('date') == SESS and isinstance(r.get('chg'), (int, float)) and abs(r['chg']) >= 9.5} | {'IBCT', 'DGTZ'})
for k in codes:
    r = R['rows'][k]; r['price_unconfirmed'] = True
    if r.get('computed') and not r.get('withheld'): r['direction_withheld'] = True
R['counts']['price_provisional'] = sum(1 for r in R['rows'].values() if r.get('price_provisional')); R['counts']['direction_withheld'] = sum(1 for r in R['rows'].values() if r.get('direction_withheld')); R['counts']['price_unconfirmed'] = len(codes)
open(p, 'w', encoding='utf8').write(json.dumps(R, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + ('\n' if raw.endswith('\n') else ''))
print(codes, R['counts']['price_provisional'], R['counts']['direction_withheld'])
