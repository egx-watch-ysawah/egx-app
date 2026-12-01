#!/usr/bin/env python3
"""close_build_check.py DATE [--root .]: after-close build checks. Prints counts; exit 1 on any failure.
1. store/session_extend_report.json is for DATE; extended / (extended + not held and not a plain 'no row' exclusion) >= 90 percent and at least 100 codes.
2. Every store index row that has a price is dated DATE, or its code is in the report's excluded list (held codes, no row, move not reconciled), or it keeps an older date
   because it had no TradingView segment (Starta-only codes); no row is dated after DATE.
3. Every code extended today has a last TradingView segment with volume_final true when fetched at or after 15:30 Cairo (final_close_rule.py), and none is marked final earlier.
4. ranges.json has no price_provisional true on a final close; price_unconfirmed rows carry direction_withheld when computed and not withheld.
5. flow_signal.json session is DATE; slim rows agree with ranges.json on price_provisional / price_unconfirmed.
6. UTOP pb price equals the store close on its own price_date.
Counts printed: official (Starta bar for DATE) / TradingView final / TradingView not final / held / no bars / total."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import is_final
from store_extend_session import HELD
def main(root, date):
    J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8')); bad = []
    rep = J('store/session_extend_report.json'); I = J('store/index.json')['rows']; man = J('store/manifest.json')['rows']; R = J('fairvalue/ranges.json')
    if rep.get('date') != date: bad.append('session_extend_report is for %s, not %s' % (rep.get('date'), date))
    ext, exc = rep.get('extended', {}), rep.get('excluded', {})
    held = sorted(set(c for c, why in exc.items() if why in ('old_close_hold', 'close_unconfirmed')) | {c for c in HELD if c in I and (I[c].get('date') or '') < date})
    pool = len(ext) + len([c for c, why in exc.items() if c not in held and not why.startswith('no row') and not why.startswith('no TradingView row') and not why.startswith('already has')])
    if len(ext) < 100 or (pool and len(ext) / pool < 0.9): bad.append('only %d of %d codes extended' % (len(ext), pool))
    nofin = nonfin = starta = 0
    for r in man:
        c = r['code']
        if r['status'] == 'none': continue
        d = (I.get(c) or {}).get('date')
        if d and d > date: bad.append('%s dated %s after %s' % (c, d, date))
        if c in ext:
            f = J('store/%s.json' % c); s = f['segments'][-1]
            if s['source'] != 'TradingView' or s.get('to') != date or s.get('volume_final') is not is_final(s.get('fetched_at'), date): bad.append('%s last segment not as the final-close rule says' % c)
            elif s['volume_final']: nofin += 1
            else: nonfin += 1
        elif d == date and r['segments'][-1]['source'] != 'TradingView': starta += 1
        elif d != date and c not in exc and r['segments'][-1]['source'] == 'TradingView': bad.append('%s is on %s with a TradingView segment and no exclusion reason' % (c, d))
    prov = [c for c, r in R['rows'].items() if r.get('price_provisional') is True and (I.get(c) or {}).get('date') == date and c in ext and (J('store/%s.json' % c)['segments'][-1].get('volume_final') is True)]
    if prov: bad.append('price_provisional true on a final close: %s' % prov[:8])
    for c, r in R['rows'].items():
        if r.get('price_unconfirmed') is True and r.get('computed') and not r.get('withheld') and r.get('direction_withheld') is not True: bad.append('%s unconfirmed without direction_withheld' % c)
    fs = J('flow_signal.json')
    if fs.get('session') != date: bad.append('flow_signal session %s != %s' % (fs.get('session'), date))
    S = J('fairvalue/ranges_slim.json')['rows']
    for c, s in S.items():
        for k in ('price_provisional', 'price_unconfirmed'):
            if (c in R['rows']) and (s.get(k) or False) != (R['rows'][c].get(k) or False): bad.append('slim %s %s differs from ranges.json' % (c, k)); break
    try:
        u = J('studies_rest/studies_rest/pb/UTOP.json'); f = J('store/UTOP.json'); bar = [b for b in f['bars'] if b[0] == u['price_date']]
        if not bar or abs(bar[0][4] - u['price']) > 1e-9: bad.append('UTOP pb price %s is not the store close on %s' % (u.get('price'), u.get('price_date')))
    except FileNotFoundError: pass
    counts = {'date': date, 'official_starta': starta, 'tradingview_final': nofin, 'tradingview_not_final': nonfin, 'held': len(held), 'excluded_other': len([c for c in exc if c not in held]), 'no_bars': len([r for r in man if r['status'] == 'none']), 'total': len(man)}
    print(json.dumps(counts, ensure_ascii=False)); print('excluded:', json.dumps(exc, ensure_ascii=False)[:1500])
    if bad: print('FAIL', len(bad), bad[:12]); sys.exit(1)
    print('close-build checks ok')
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('--root', default='.'); a = ap.parse_args(); main(os.path.abspath(a.root), a.date)
