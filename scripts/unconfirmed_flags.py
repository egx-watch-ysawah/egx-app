#!/usr/bin/env python3
"""unconfirmed_flags.py: mark prices that are still 'قيد التأكيد' (parent decision 1 Dec 2026). Codes: a move of 9.5% or more on the session date in the store, plus IBCT and DGTZ, which have two different TradingView readings and no second source.
Sets price_unconfirmed true on the ranges.json row (the number itself is doubtful, whatever the source); a computed, non-withheld row also gets direction_withheld true.
price_provisional is NOT set here: TradingView closes after 15:30 Cairo are final (final_close_rule.py), so only the price_unconfirmed label ("قيد التأكيد") shows.
Run after ranges_reprice.py and price_only_sync.py. Usage: python3 scripts/unconfirmed_flags.py <root> [SESSION_DATE, default the newest store date]"""
import json, sys
root = sys.argv[1]; I = json.load(open(f'{root}/store/index.json'))['rows']; SESS = sys.argv[2] if len(sys.argv) > 2 else max(r.get('date') or '' for r in I.values()); p = f'{root}/fairvalue/ranges.json'; raw = open(p, encoding='utf8').read(); R = json.loads(raw)
# DGTZ exception (QA 2 Dec 2026): once card_status.json holds DGTZ as price_check 'independent_match' for the store bar's own date (owner rule 2 Dec 07:35: TV close overridden by TV's next open plus an independent close),
# the flag is not set again by the sweep. DGTZ is not extended to a newer bar (store_extend_session holds it), so the released 1 Dec 2.00 stays as the card shows it.
try:
    _cs = json.load(open(f'{root}/fairvalue/card_status.json')); _d = (_cs.get('rows') or {}).get('DGTZ') or {}
    _rel = _d.get('price_check') == 'independent_match' and _d.get('close_date') == (I.get('DGTZ') or {}).get('date') and _d.get('close') == (I.get('DGTZ') or {}).get('close')
except Exception: _rel = False
codes = sorted({k for k, r in I.items() if r.get('date') == SESS and isinstance(r.get('chg'), (int, float)) and abs(r['chg']) >= 9.5} | ({'IBCT'} if _rel else {'IBCT', 'DGTZ'}))
codes = [k for k in codes if not (_rel and k == 'DGTZ')]
# carry-over (2 Dec 2026): a code whose store bar is still an older session (not extended, e.g. CRST held by the 12% guard) keeps the flag it had in the committed ranges.json
import subprocess
try: _prev = json.loads(subprocess.run(['git', '-C', root, 'show', 'HEAD:fairvalue/ranges.json'], capture_output=True, check=True).stdout.decode('utf8'))['rows']
except Exception: _prev = {}
codes = sorted(set(codes) | {k for k, r in _prev.items() if r.get('price_unconfirmed') and k in I and (I[k].get('date') or '') < SESS and k in R['rows']})
for k in codes:
    r = R['rows'][k]; r['price_unconfirmed'] = True
    if r.get('computed') and not r.get('withheld'): r['direction_withheld'] = True
R['counts']['price_provisional'] = sum(1 for r in R['rows'].values() if r.get('price_provisional')); R['counts']['direction_withheld'] = sum(1 for r in R['rows'].values() if r.get('direction_withheld')); R['counts']['price_unconfirmed'] = len(codes)
open(p, 'w', encoding='utf8').write(json.dumps(R, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + ('\n' if raw.endswith('\n') else ''))
print(codes, R['counts']['price_provisional'], R['counts']['direction_withheld'])
