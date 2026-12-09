#!/usr/bin/env python3
"""store_extend_session.py DATE: append the TradingView close of session DATE to every store file whose last bar is the previous session and whose last
segment is TradingView. OFFLINE except it reads two files already in the repo/work dir: tv_close_hist.json (post-15:20 scan bars) and, for
TradingView-only codes, an extra fetch file (--fetch FILE: {"rows": {CODE: [{date,open,high,low,close,volume}...]}}).
Per code, no bar is added (and the code is listed with the reason) when: it is on the hold list, no row for DATE, the bar is invalid, the close moves
more than 12 percent against the previous close, or the overlapping stored dates (last 3) disagree with the fetch by more than 0.5 percent.
Bars: [date, o, h, l, c, v]; the segment is final (volume_final true) when the fetch time is after 15:30 Cairo of DATE (final_close_rule.py), else not final. Refreshes store/manifest.json and writes store/session_extend_report.json."""
import argparse, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from final_close_rule import is_final
HELD = {}
TV = 'TradingView'; KEEP = 420; MAXMOVE = 0.12; OVL = 0.005
dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
def ok(b):
    d, o, h, l, c, v = b
    return all(isinstance(x, (int, float)) and x == x for x in (o, h, l, c, v)) and 0 < l <= min(o, c) <= max(o, c) <= h and v > 0
def main(root, date, fetch):
    J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
    hist = J('tv_close_hist.json')['days'].get(date, {}).get('rows', {}); man = J('store/manifest.json')
    extra = json.load(open(fetch))['rows'] if fetch else {}
    ext, excl, src = {}, {}, {}
    for r in man['rows']:
        c = r['code']
        if r['status'] == 'none' or r['segments'][-1]['source'] != TV: continue
        f = J('store/%s.json' % c); last = f['bars'][-1]
        if c in HELD: excl[c] = HELD[c]; continue
        if last[0] >= date: excl[c] = 'already has %s' % date; continue
        b = None
        if c in hist and c not in extra: b = [date] + list(hist[c][:5]); src[c] = 'tv_close_hist.json'; built = J('tv_close_hist.json')['days'][date]['built']
        elif c in extra:
            rows = {x['date']: x for x in extra[c]}
            if date not in rows: excl[c] = 'no row for %s in the fetch' % date; continue
            for d0 in [x[0] for x in f['bars'][-3:]]:
                if d0 in rows and abs(rows[d0]['close'] / [x for x in f['bars'] if x[0] == d0][0][4] - 1) > OVL: excl[c] = 'fetch disagrees with stored close on %s' % d0; b = 'x'; break
            if b == 'x': continue
            x = rows[date]; b = [date, x['open'], x['high'], x['low'], x['close'], x['volume']]; src[c] = 'TradingView chart fetch'; built = J('tv_close_hist.json')['days'][date]['built']
        else: excl[c] = 'no TradingView row for %s' % date; continue
        if not ok(b): excl[c] = 'invalid bar'; continue
        mv = b[4] / last[4] - 1
        if abs(mv) > MAXMOVE: excl[c] = 'move %+.1f%% vs previous close %s (not reconciled)' % (mv * 100, last[4]); continue
        bars = (f['bars'] + [b])[-KEEP:]
        seg = f['segments'][-1]; seg['to'] = date; seg['as_of'] = date; seg['bars'] = seg['bars'] + 1; seg['via'] = seg['via'] + ' + ' + src[c]; seg['fetched_at'] = built; seg['volume_final'] = is_final(built, date)   # TradingView close taken after 15:30 Cairo is final (standing rule)
        if len(f['segments']) == 1: seg['from'] = bars[0][0]; seg['bars'] = len(bars)
        else: f['segments'][0]['from'] = bars[0][0]; f['segments'][0]['bars'] = len([x for x in bars if x[0] <= f['segments'][0]['to']]); seg['bars'] = len([x for x in bars if x[0] > f['segments'][0]['to']])
        f.update(bars=bars, as_of=date, fetched_at=built, bars_count=len(bars))
        open(os.path.join(root, 'store/%s.json' % c), 'w', encoding='utf8').write(dump(f))
        ext[c] = src[c]
        r.update(as_of=date, bars=len(bars), segments=[{k: v for k, v in s.items() if k in ('source', 'from', 'to', 'bars', 'as_of')} for s in f['segments']])
    open(os.path.join(root, 'store/manifest.json'), 'w', encoding='utf8').write(dump(man))
    rep = {'date': date, 'extended_count': len(ext), 'extended': ext, 'excluded_count': len(excl), 'excluded': dict(sorted(excl.items()))}
    open(os.path.join(root, 'store/session_extend_report.json'), 'w', encoding='utf8').write(json.dumps(rep, ensure_ascii=False, indent=1))
    if ext:
        # store/index.json is built from the store files, so any refresh that moves a bar has to rebuild it here:
        # a single-name refresh run outside the build used to leave that name's index row on an older close
        try:
            subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'store_index.mjs'), '--root', root],
                           cwd=root, check=True, stdout=subprocess.DEVNULL)
            print('store/index.json rebuilt for %d extended code(s)' % len(ext))
        except Exception as e:
            print('warning: store/index.json NOT rebuilt (%s); close-build step 2 rebuilds it, a manual run must rerun node scripts/store_index.mjs' % e)
    print(json.dumps({k: rep[k] for k in ('extended_count', 'excluded_count')}), json.dumps(rep['excluded'], ensure_ascii=False))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('--root', default='.'); ap.add_argument('--fetch'); a = ap.parse_args(); main(os.path.abspath(a.root), a.date, a.fetch)
