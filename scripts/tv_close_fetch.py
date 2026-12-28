#!/usr/bin/env python3
"""tv_close_fetch.py DATE OUT.json [--root .]: public TradingView daily chart bars (no login, no key) for the codes that have no second source, so every code gets the close of DATE.
Codes: store files whose segments are all TradingView, except the hold list. One request per code through tv_gap6.tv_rows, paced 1 s. The window is the last 8 bars for a series that is current, and as many bars as the code's own hole needs for one whose store series stops before DATE (see window()).
A code that is not the symbol the feed carries is read through tv_symbol_alias.py, and the alias prints when it fires.
Stops at the FIRST error that is not a plain 'symbol error' (a block, a 429, a captcha, a timeout, a handshake refusal): nothing is retried and nothing is worked around.
The rows fetched so far are written, the stop is recorded under "stopped" and the exit code is 3. A 'symbol error' only lists that code under "errors".
Output: {"rows": {CODE: [{date,open,high,low,close,volume}]}, "times": {CODE: iso}, "errors": {CODE: text}, "stopped": null | {"code","error"}, "fetched_at": iso}
"times" is when each code's own bars were taken, and it is the time a writer must judge the settlement on: the run's
fetched_at is written last, so a code fetched at the start of a long run would be stamped with a later time than its
bars were read at.
This is a standing automated fetch of ~120 public chart series once per trading day. The close-build workflow runs it only when the repository variable TV_FETCH_ENABLED is 'true'."""
import argparse, datetime, json, os, sys, time
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tv_symbol_alias as AL
HELD = ('SWDY', 'AMIA')
def tv_only_codes(root):
    out = []
    for fn in sorted(os.listdir(os.path.join(root, 'store'))):
        if not fn[:1].isupper() or not fn.endswith('.json') or fn[:-5] in HELD: continue
        sg = json.load(open(os.path.join(root, 'store', fn), encoding='utf8')).get('segments') or []
        if sg and all(s.get('source') == 'TradingView' for s in sg): out.append(fn[:-5])
    return out
def none_codes(root):
    # tv_only_codes walks store files, so a code with no store file at all is invisible to it: the rows the manifest records as
    # status none are exactly the codes nobody ever asked the source for, and no later step could create their series either.
    man = json.load(open(os.path.join(root, 'store', 'manifest.json'), encoding='utf8'))
    return [r['code'] for r in man.get('rows', []) if r.get('status') == 'none']
def window(code, date, root, base):
    """Bars to ask the feed for. A current series needs the last 8; a code whose own series stops before DATE needs
    every session between its last bar and DATE, because store_extend_session --repair walks a code's missing sessions
    OLDEST FIRST: 8 bars reaches back eight sessions, so a longer hole left the repair with no fetch row for the first
    date it needed and the code stopped there (28 December 2026: CFGH 17 Dec, CPCI 16 Dec, EGSA 22 Dec, ELNA 13 Dec,
    ELSH 20 Dec, MPRC 13 Dec - all reported no_fetch_row_for_<the first date the hole began>).
    Three bars per calendar day so a weekend or a holiday inside the hole cannot shorten the window below the
    sessions the repair has to walk; capped at 400, which is what a new series already asks for."""
    if base > 8: return base, 'new series'
    try:
        bars = json.load(open(os.path.join(root, 'store', code + '.json'), encoding='utf8')).get('bars') or []
        last = bars[-1][0]
        days = (datetime.date.fromisoformat(date) - datetime.date.fromisoformat(last)).days
    except Exception:
        return base, ''
    if days <= 1: return base, ''
    return min(400, base + 3 * days), 'store ends %s, %d calendar days before %s' % (last, days, date)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('out'); ap.add_argument('--root', default='.'); ap.add_argument('--budget', type=int, default=600); a = ap.parse_args()
    import tv_gap6 as t
    rows, errs, stopped, t0 = {}, {}, None, time.time()
    times = {}
    new = none_codes(os.path.abspath(a.root))
    aliases = AL.load()
    for c in tv_only_codes(os.path.abspath(a.root)) + new:
        if time.time() - t0 > a.budget: stopped = {'code': c, 'error': 'time budget %ds reached' % a.budget}; break
        sym, al = AL.symbol_for(c, aliases)
        if al: print('ALIAS: %s read from feed symbol %s (verified %s)' % (c, sym, al.get('verified')))
        n, why = window(c, a.date, os.path.abspath(a.root), 200 if c in new else 8)
        if why and c not in new: print('WINDOW: %s asks for %d bars - %s' % (c, n, why))
        try: rows[c] = t.tv_rows(sym, n)  # a new series starts from all the history the source will give
        except RuntimeError as e:
            if 'symbol error' in str(e): errs[c] = str(e)
            else: stopped = {'code': c, 'error': str(e)}; break
        except Exception as e: stopped = {'code': c, 'error': repr(e)}; break
        if c in rows: times[c] = datetime.datetime.now(ZoneInfo('Africa/Cairo')).isoformat(timespec='seconds')
        time.sleep(1.0)
    doc = {'date': a.date, 'rows': rows, 'times': times, 'errors': errs, 'stopped': stopped, 'fetched_at': datetime.datetime.now(ZoneInfo('Africa/Cairo')).isoformat(timespec='seconds')}
    json.dump(doc, open(a.out, 'w'), ensure_ascii=False)
    print(json.dumps({'codes_ok': len(rows), 'symbol_errors': len(errs), 'stopped': stopped}, ensure_ascii=False)); sys.exit(3 if stopped else 0)
if __name__ == '__main__': main()
