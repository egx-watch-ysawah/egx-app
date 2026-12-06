#!/usr/bin/env python3
"""flow_hist_append_tv.py: adds the stored TradingView sessions (store/CODE.json second segment, volume not final) to the flow history, for the codes the seed holds.
Only dates after the seed's last row. Fails (exit 1, writes nothing) if the store's last Starta bar disagrees with the seed bar for the same date
(prices within 0.05%, volume exact), or if a run excludes more bars than the systemic limit.
Every bar is kept: this step annotates the history, it never alters it. A close moving more than 12% on ordinary volume, or more than 40% on any volume,
is recorded as an anomaly with its numbers and the bar stays in the series; a move over 12% on more than 3x the 60-session median volume is recorded as a
repricing, which is a different note. Nothing is dropped and no stock move stops the build. When three or more codes carry an anomaly the run says so loudly
in its output and in MOVES_OUT, because that many is not one bad tick but a feed or an adjustment problem somebody has to look at.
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
    new, errors, moves, anomalies, skipped = {}, [], [], [], {}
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
        for b in add:
            ch = b[4] / prev - 1
            base_vol = statistics.median(vols[-MEDIAN_N:]) if vols else 0
            x = (b[5] / base_vol) if base_vol else 0
            if abs(ch) > MOVE_LIMIT:
                rec = {'code': c, 'date': b[0], 'move_pct': round(ch * 100, 2), 'close': b[4], 'volume': b[5],
                       'median_volume_60': base_vol, 'volume_x': round(x, 2)}
                if abs(ch) > CEILING:
                    rec['kind'] = 'anomaly'; rec['note'] = 'over the 40%% ceiling (%+.1f%%)' % (ch * 100); anomalies.append(rec)
                elif x > VOL_X:
                    rec['kind'] = 'repricing'; moves.append(rec)
                else:
                    rec['kind'] = 'anomaly'; rec['note'] = 'over 12%% on ordinary volume (%sx the 60-session median)' % (round(x, 2) if base_vol else 'no'); anomalies.append(rec)
            vols.append(float(b[5])); prev = b[4]
        if add: new[c] = [{'date': b[0], 'open': b[1], 'high': b[2], 'low': b[3], 'close': b[4], 'adj_close': b[4], 'volume': b[5]} for b in add]
    codes = sorted(set(e['code'] for e in anomalies))
    notice = ''
    if len(codes) >= SYSTEMIC_NOTICE:
        notice = ('ATTENTION: %d codes have an anomalous bar in this run (%s). Every bar was kept, so the series is unaltered, but that many is not one bad tick: it looks like a feed or an adjustment problem and someone should look at it.' % (len(codes), ', '.join(codes)))
    json.dump({'generated': os.environ.get('FLOW_MOVES_STAMP', ''), 'moves': moves, 'anomalies': anomalies,
               'anomalous_codes': codes, 'notice': notice}, open(moves_out, 'w'), ensure_ascii=False, indent=1)
    if notice: print(notice)
    for m in moves: print('WARN repricing kept: %s %s %+.1f%% on %sx the 60-session median volume (%s of %s)' % (m['code'], m['date'], m['move_pct'], m['volume_x'], m['volume'], m['median_volume_60']))
    for e in anomalies: print('WARN anomalous bar kept: %s %s %+.1f%% (%s)' % (e['code'], e['date'], e['move_pct'], e['note']))
    if errors: print('FAIL', len(errors), errors[:6]); sys.exit(1)
    json.dump(new, open(out, 'w'), separators=(',', ':'))
    print(json.dumps({'appended_codes': len(new), 'kept_repricings': len(moves), 'anomalous_bars': len(anomalies), 'anomalous_codes': len(codes), 'codes_in_run': len(base), 'skipped': skipped}, ensure_ascii=False))
if __name__ == '__main__': main(*sys.argv[1:])
