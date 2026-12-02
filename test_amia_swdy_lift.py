#!/usr/bin/env python3
"""test_amia_swdy_lift.py: data-presence regression for the AMIA/SWDY price-hold lift (2 Dec 2026).
Asserts the DATA behind the lift, not only that the hold list changed: store bars, the settled
30-Nov closes (user-approved source rule: independent close overrides the contradicted TV prelim
print), the TradingView segment, the index rows, and the tv_extend_report settlement."""
import json, os, sys
root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
bad = []
def chk(name, cond):
    if not cond: bad.append(name)
EXPECT = {'AMIA': {'2026-11-29': 15.52, '2026-11-30': 15.93, '2026-12-01': 16.03, 'close': 16.03, 'chg': 0.63},
          'SWDY': {'2026-11-29': 116.4, '2026-11-30': 117.01, '2026-12-01': 120.0, 'close': 120, 'chg': 2.56}}
idx = J('store/index.json')['rows']; man = {r['code']: r for r in J('store/manifest.json')['rows']}
rep = J('store/tv_extend_report.json')
for c, e in EXPECT.items():
    f = J('store/%s.json' % c)
    bars = {b[0]: b for b in f['bars']}
    chk(c + ' has all 3 sessions', all(d in bars for d in ('2026-11-29', '2026-11-30', '2026-12-01')))
    for d in ('2026-11-29', '2026-11-30', '2026-12-01'):
        if d in bars:
            chk('%s close %s == %s' % (c, d, e[d]), bars[d][4] == e[d])
            o, h, l, cl, v = bars[d][1:6]
            chk('%s bar %s valid OHLCV' % (c, d), 0 < l <= min(o, cl) <= max(o, cl) <= h and v > 0)
    seg = f['segments'][-1]
    chk(c + ' TV segment', seg['source'] == 'TradingView' and seg['from'] == '2026-11-29' and seg['to'] == '2026-12-01' and seg['bars'] == 3 and seg['volume_final'] is True)
    chk(c + ' override note', 'close_2026-11-30_tv_prelim_overridden' in seg['notes'])
    r = idx[c]
    chk('%s index close/date' % c, r['close'] == e['close'] and r['date'] == '2026-12-01' and r['prev_date'] == '2026-11-30')
    chk('%s index chg' % c, abs(r['chg'] - e['chg']) < 0.005)
    chk('%s index status normal' % c, r.get('status') == 'normal' and not r.get('price_provisional'))
    chk(c + ' manifest', man[c]['as_of'] == '2026-12-01' and len(man[c]['segments']) == 2)
    chk(c + ' report settled', c in rep['extended'] and c not in rep['excluded'] and rep['settlements'][c]['close_2026-11-30_written'] == e['2026-11-30'])
chk('report counts', rep['extended_count'] == len(rep['extended']) and rep['excluded_count'] == len(rep['excluded']))
chk('still held: ARCC CIEB ISPH OBRI TAQA ASCM', all(rep['excluded'].get(c) for c in ('ARCC', 'CIEB', 'ISPH', 'OBRI', 'TAQA', 'ASCM')))
chk('ASCM index press stamp intact', idx['ASCM']['close'] == 55.0 and idx['ASCM']['date'] == '2026-11-30')
print('FAIL ' + '; '.join(bad) if bad else 'ALL PASS (%d checks)' % (len(EXPECT) * 12 + 3))
sys.exit(1 if bad else 0)
