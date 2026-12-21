#!/usr/bin/env python3
# one-off: appended the stored TradingView closes after a Starta-only code's last bar, as a second labelled segment in store/CODE.json. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""store_extend_tv.py: append the stored TradingView closes of the sessions after a Starta-only code's last bar (tv_close_hist.json) as a second,
labelled source segment in store/CODE.json, then refresh store/manifest.json. OFFLINE. Standard library only. Run before scripts/store_index.mjs.

For each store file whose last segment is Starta Markets: take the consecutive sessions after its last bar that have a stored TradingView row.
A code is left unchanged (and listed with the reason) if: it is on the deliberate hold list, the next session has no row, a bar is invalid,
the close moves more than 12 percent against the previous close (a bonus issue or a split would show up here), or a later session has no row after a gap.
Bars are copied unchanged from tv_close_hist.json: [date, open, high, low, close, volume]. The segment is final (volume_final true) when it was fetched after 15:30 Cairo of its last session (final_close_rule.py), else not final.
Writes store/tv_extend_report.json with the extended and the excluded codes."""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import is_final
HELD = {}
STARTA, TV = 'Starta Markets', 'TradingView'
# 'adjustment: splits' says the feed adjusted the series; this note says we have not checked that adjustment
# against a disclosure. Sharing the word 'splits' made the pair read as a contradiction; they are two facts.
TV_NOTES = ['dividends_not_adjusted', 'adjustment_unverified_against_disclosure']
MAXMOVE = 0.12; KEEP = 420
def dump(o): return json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
def ok(b):
    d, o, h, l, c, v = b
    return all(isinstance(x, (int, float)) and x == x for x in (o, h, l, c, v)) and 0 < l <= min(o, c) <= max(o, c) <= h and v > 0
def main(root):
    J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
    days = J('tv_close_hist.json')['days']; man = J('store/manifest.json')
    dates = sorted(days)
    ext, excl = {}, {}
    for r in man['rows']:
        c = r['code']
        if r['status'] == 'none' or r['segments'][-1]['source'] != STARTA or len(r['segments']) != 1: continue
        f = J('store/%s.json' % c); last = f['bars'][-1]
        if c in HELD: excl[c] = HELD[c]; continue
        add = []
        nxt = [d for d in dates if d > last[0]]
        for d in nxt:
            row = days[d]['rows'].get(c)
            if not row: excl[c] = 'no TradingView row on %s' % d if not add else 'gap on %s (kept %s only)' % (d, ','.join(x[0] for x in add)); break
            # PER CODE here, where the times are per code's own date: a scan built before the 15:30 Cairo settlement
            # carries the last price traded, not the close, so this code is left exactly as it is rather than given a
            # price the market had not settled on. The reason names the date and the build time the scan recorded.
            db = days[d].get('built')
            if not db or not is_final(db, d):
                excl[c] = 'scan for %s was built %s, before the 15:30 Cairo settlement' % (d, db or 'at no recorded time')
                add = []; break
            b = [d] + list(row[:5])
            if not ok(b): excl[c] = 'invalid bar %s' % d; add = []; break
            prev = (add[-1] if add else last)[4]
            mv = b[4] / prev - 1
            if abs(mv) > MAXMOVE: excl[c] = 'move %+.1f%% on %s vs previous close %s (not reconciled: split, bonus or a bad print)' % (mv * 100, d, prev); add = []; break
            add.append(b)
        if not add: excl.setdefault(c, 'no later TradingView session stored'); continue
        if len(add) < len(nxt) and c not in excl: pass
        ext[c] = add
        bars = (f['bars'] + add)[-KEEP:]
        built = max(days[b[0]]['built'] for b in add)
        notes = list(TV_NOTES)
        f['segments'].append({'source': TV, 'from': add[0][0], 'to': add[-1][0], 'bars': len(add), 'as_of': add[-1][0], 'via': 'tv_close_hist.json', 'fetched_at': built, 'volume_final': is_final(built, add[-1][0]), 'notes': notes})
        f['segments'][0]['bars'] = len([b for b in bars if b[0] <= last[0]]); f['segments'][0]['from'] = bars[0][0]
        f.update(bars=bars, as_of=add[-1][0], fetched_at=built, source=STARTA + ' + ' + TV, notes=notes, bars_count=len(bars))
        open(os.path.join(root, 'store/%s.json' % c), 'w', encoding='utf8').write(dump(f))
        r.update(source=f['source'], as_of=f['as_of'], bars=len(bars), notes=notes, segments=[{k: v for k, v in s.items() if k in ('source', 'from', 'to', 'bars', 'as_of')} for s in f['segments']])
    open(os.path.join(root, 'store/manifest.json'), 'w', encoding='utf8').write(dump(man))
    rep = {'tv_sessions_available': dates, 'extended': {c: [b[0] for b in v] for c, v in sorted(ext.items())}, 'extended_count': len(ext), 'excluded': dict(sorted(excl.items())), 'excluded_count': len(excl)}
    open(os.path.join(root, 'store/tv_extend_report.json'), 'w', encoding='utf8').write(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps({k: rep[k] for k in ('extended_count', 'excluded_count')}), json.dumps(rep['excluded'], ensure_ascii=False))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--root', default='.'); main(os.path.abspath(ap.parse_args().root))
