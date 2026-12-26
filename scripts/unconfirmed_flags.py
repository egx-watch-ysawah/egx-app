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
    # the ground travels with the flag (parent ruling 22 Dec 2026): a withheld direction must say which of the two grounds it
    # used - a doubtful price here, a withheld band elsewhere - so a reader and a test never infer it from the reason string.
    if r.get('computed') and not r.get('withheld'):
        r['direction_withheld'] = True; r['direction_ground'] = 'price_unconfirmed'
# the other two grounds are named here too, from the row's own evidence, so a withheld direction never travels without
# saying which one it stands on (parent ruling 22 Dec 2026): a band that was computed and then withdrawn is not the same
# record as a row that never had a band to point at, and a reader who sees the first will ask why, the second is not a why.
for k, r in R['rows'].items():
    if r.get('direction_withheld') is not True or r.get('direction_ground'): continue
    # A WITHHELD ROW WITH NO BAND IS STANDING ON A WITHDRAWN BAND, WHATEVER PATH WITHDREW IT (26 December 2026). The flag
    # used to be written only by band_guard_below.py, so it existed only for the withdrawals that went through the guard.
    # EASB (the corporate-action restatement) and MPRC / RUBX (series and source in different units) were withheld by hand,
    # carried direction_withheld with no ground at all, and F4 in test_v86_finalclose was red on those three codes: a
    # withheld direction that says nothing about why. The ground now follows from the row's own state, so the next
    # withdrawal by any path carries it too.
    # Deliberately only where a ground is actually needed: spraying band_withdrawn across all 27 withheld rows would assert a
    # withdrawal for rows that may never have had a band, and every other reader of the flag would start treating them as
    # withdrawn. band_guard_below.py keeps writing it on the paths that withdraw a band itself.
    if r.get('price_unconfirmed') is True: r['direction_ground'] = 'price_unconfirmed'
    elif r.get('band_withdrawn') is True: r['direction_ground'] = 'band_withdrawn'
    elif r.get('withheld') is True and not isinstance(r.get('range'), dict):
        r['band_withdrawn'] = True; r['direction_ground'] = 'band_withdrawn'
    elif (r.get('band_kind') == 'none' and r.get('reason') == 'band_far_above_price'
          and isinstance(r.get('guard_price'), (int, float)) and str(r.get('withheld_note') or '').strip()):
        # THE THIRD GROUND, WHICH THE TEST HAS CARRIED AS AN OPEN ITEM SINCE 23 DECEMBER 2026, closed here: TWSA's band was
        # withdrawn because its low bound sat 4.45x above the market price, and the row said so in its own reason and
        # withheld_note while direction_ground stayed null. The test special-cased it; now the row names the ground in the
        # machine field too, from the same evidence the test reads.
        r['direction_ground'] = 'band_far_above_price'
    else: r['direction_ground'] = None
R['counts']['price_provisional'] = sum(1 for r in R['rows'].values() if r.get('price_provisional')); R['counts']['direction_withheld'] = sum(1 for r in R['rows'].values() if r.get('direction_withheld')); R['counts']['price_unconfirmed'] = len(codes)
open(p, 'w', encoding='utf8').write(json.dumps(R, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + ('\n' if raw.endswith('\n') else ''))
print(codes, R['counts']['price_provisional'], R['counts']['direction_withheld'])
