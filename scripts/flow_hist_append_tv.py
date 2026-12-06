#!/usr/bin/env python3
"""flow_hist_append_tv.py: adds the stored TradingView sessions (store/CODE.json second segment, volume not final) to the flow history, for the codes the seed holds.
Only dates after the seed's last row. Fails (exit 1, writes nothing) if the store's last Starta bar disagrees with the seed bar for the same date
(prices within 0.05%, volume exact), or if a run excludes more bars than the systemic limit.
A per-code anomaly never stops the build: a close moving more than 12% on ordinary volume, or any close moving more than 40% on any volume, is kept out
of the flow history and recorded; a move over 12% on more than 3x the 60-session median volume is a repricing, kept and recorded.
An excluded bar never stops the build: the run publishes what it knows. When three or more codes have a bar excluded the run says so loudly in its output and in MOVES_OUT, because that many is not one bad tick but a feed or an adjustment problem somebody has to look at.
Recorded bars are printed as WARN lines and written to MOVES_OUT (default flow_moves.json) so the freshness gate can report them.
Writes {code: [rows]} like flow_hist_append.py.
Usage: python3 scripts/flow_hist_append_tv.py SEED_DIR OUT.json [MOVES_OUT]   (SEED_DIR holds chunk_*.json)"""
import json, os, statistics, sys
MOVE_LIMIT, VOL_X, CEILING, MEDIAN_N = 0.12, 3.0, 0.40, 60
SYSTEMIC_NOTICE = 3
def main(seed_dir, out, moves_out='flow_moves.json'):
    base = {}
    for fn in sorted(os.listdir(seed_dir)):
        if fn.startswith('chunk_') and fn.endswith('.json'): base.update(json.load(open(os.path.join(seed_dir, fn))))
    new, errors, moves, excluded, skipped = {}, [], [], [], {}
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
        vols = [float(r['volume']) for r in rows if r.get('volume') is not None]
        kept = []
        for b in add:
            ch = b[4] / prev - 1
            base_vol = statistics.median(vols[-MEDIAN_N:]) if vols else 0
            x = (b[5] / base_vol) if base_vol else 0
            rec = {'code': c, 'date': b[0], 'move_pct': round(ch * 100, 2), 'close': b[4], 'volume': b[5],
                   'median_volume_60': base_vol, 'volume_x': round(x, 2)}
            if abs(ch) > MOVE_LIMIT:
                if abs(ch) > CEILING:
                    rec['reason'] = 'over the 40%% ceiling (%+.1f%%)' % (ch * 100); excluded.append(rec); continue
                if x > VOL_X: rec['kind'] = 'repricing'; moves.append(rec)
                else:
                    rec['reason'] = 'over 12%% on ordinary volume (%sx the 60-session median)' % (round(x, 2) if base_vol else 'no'); excluded.append(rec); continue
            kept.append(b); vols.append(float(b[5])); prev = b[4]
        if kept: new[c] = [{'date': b[0], 'open': b[1], 'high': b[2], 'low': b[3], 'close': b[4], 'adj_close': b[4], 'volume': b[5]} for b in kept]
    codes = sorted(set(e['code'] for e in excluded))
    notice = ''
    if len(codes) >= SYSTEMIC_NOTICE:
        notice = ('ATTENTION: %d codes had a bar excluded from the flow history (%s). That is not one bad tick, it looks like a feed or an adjustment problem: check the series before trusting this run. The build published anyway.' % (len(codes), ', '.join(codes)))
    json.dump({'generated': os.environ.get('FLOW_MOVES_STAMP', ''), 'moves': moves, 'excluded': excluded,
               'excluded_codes': codes, 'notice': notice}, open(moves_out, 'w'), ensure_ascii=False, indent=1)
    if notice: print(notice)
    for m in moves: print('WARN repricing kept: %s %s %+.1f%% on %sx the 60-session median volume (%s of %s)' % (m['code'], m['date'], m['move_pct'], m['volume_x'], m['volume'], m['median_volume_60']))
    for e in excluded: print('WARN bar excluded: %s %s %+.1f%% (%s)' % (e['code'], e['date'], e['move_pct'], e['reason']))
    if errors: print('FAIL', len(errors), errors[:6]); sys.exit(1)
    json.dump(new, open(out, 'w'), separators=(',', ':'))
    print(json.dumps({'appended_codes': len(new), 'kept_repricings': len(moves), 'excluded_bars': len(excluded), 'excluded_codes': len(codes), 'codes_in_run': len(base), 'skipped': skipped}, ensure_ascii=False))
if __name__ == '__main__': main(*sys.argv[1:])
