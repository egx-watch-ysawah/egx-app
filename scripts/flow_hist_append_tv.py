#!/usr/bin/env python3
"""flow_hist_append_tv.py: adds the stored TradingView sessions (store/CODE.json second segment, volume not final) to the flow history, for the codes the seed holds.
Only dates after the seed's last row. Fails (exit 1, writes nothing) if the store's last Starta bar disagrees with the seed bar for the same date
(prices within 0.05%, volume exact) or a stored TradingView close moves more than 12% against the previous close. Writes {code: [rows]} like flow_hist_append.py.
Usage: python3 scripts/flow_hist_append_tv.py SEED_DIR OUT.json   (SEED_DIR holds chunk_*.json)"""
import json, os, sys
def main(seed_dir, out):
    base = {}
    for fn in sorted(os.listdir(seed_dir)):
        if fn.startswith('chunk_') and fn.endswith('.json'): base.update(json.load(open(os.path.join(seed_dir, fn))))
    new, errors, skipped = {}, [], {}
    for c, rows in sorted(base.items()):
        p = 'store/%s.json' % c
        if not os.path.exists(p): skipped[c] = 'no store file'; continue
        f = json.load(open(p, encoding='utf8')); seg = [s for s in f['segments'] if s['source'] == 'TradingView']
        if not seg or len(f['segments']) < 2: skipped[c] = 'no TradingView segment appended'; continue
        last = rows[-1]['date']; bars = {b[0]: b for b in f['bars']}
        sb = bars.get(last)
        if sb:
            r = rows[-1]
            for nm, x in zip(('open', 'high', 'low', 'close'), sb[1:5]):
                if abs(x - float(r[nm])) > 0.0005 * max(abs(float(r[nm])), 1e-9) + 1e-4: errors.append('%s %s %s store %s seed %s' % (c, last, nm, x, r[nm]))
            if abs(sb[5] - float(r['volume'])) > 0.5: errors.append('%s %s volume store %s seed %s' % (c, last, sb[5], r['volume']))
        else: skipped[c] = 'seed last date %s not in store' % last; continue
        add = [b for b in f['bars'] if b[0] > last]
        prev = float(rows[-1]['close'])
        for b in add:
            if abs(b[4] / prev - 1) > 0.12: errors.append('%s %s move %+.1f%%' % (c, b[0], (b[4] / prev - 1) * 100))
            prev = b[4]
        if add: new[c] = [{'date': b[0], 'open': b[1], 'high': b[2], 'low': b[3], 'close': b[4], 'adj_close': b[4], 'volume': b[5]} for b in add]
    if errors: print('FAIL', len(errors), errors[:6]); sys.exit(1)
    json.dump(new, open(out, 'w'), separators=(',', ':'))
    print(json.dumps({'appended_codes': len(new), 'skipped': skipped}, ensure_ascii=False))
if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
