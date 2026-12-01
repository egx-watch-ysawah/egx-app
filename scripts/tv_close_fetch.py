#!/usr/bin/env python3
"""tv_close_fetch.py DATE OUT.json [--root .]: public TradingView daily chart bars (no login, no key) for the codes that have no second source, so every code gets the close of DATE.
Codes: store files whose segments are all TradingView, except the hold list. One request per code through tv_gap6.tv_rows (last 8 bars), paced 1 s.
Stops at the FIRST error that is not a plain 'symbol error' (a block, a 429, a captcha, a timeout, a handshake refusal): nothing is retried and nothing is worked around.
The rows fetched so far are written, the stop is recorded under "stopped" and the exit code is 3. A 'symbol error' only lists that code under "errors".
Output: {"rows": {CODE: [{date,open,high,low,close,volume}]}, "errors": {CODE: text}, "stopped": null | {"code","error"}, "fetched_at": iso}
This is a standing automated fetch of ~120 public chart series once per trading day. The close-build workflow runs it only when the repository variable TV_FETCH_ENABLED is 'true'."""
import argparse, datetime, json, os, sys, time
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HELD = ('ARCC', 'CIEB', 'ISPH', 'OBRI', 'TAQA', 'ASCM', 'SWDY', 'AMIA')
def tv_only_codes(root):
    out = []
    for fn in sorted(os.listdir(os.path.join(root, 'store'))):
        if not fn[:1].isupper() or not fn.endswith('.json') or fn[:-5] in HELD: continue
        sg = json.load(open(os.path.join(root, 'store', fn), encoding='utf8')).get('segments') or []
        if sg and all(s.get('source') == 'TradingView' for s in sg): out.append(fn[:-5])
    return out
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('date'); ap.add_argument('out'); ap.add_argument('--root', default='.'); ap.add_argument('--budget', type=int, default=600); a = ap.parse_args()
    import tv_gap6 as t
    rows, errs, stopped, t0 = {}, {}, None, time.time()
    for c in tv_only_codes(os.path.abspath(a.root)):
        if time.time() - t0 > a.budget: stopped = {'code': c, 'error': 'time budget %ds reached' % a.budget}; break
        try: rows[c] = t.tv_rows(c, 8)
        except RuntimeError as e:
            if 'symbol error' in str(e): errs[c] = str(e)
            else: stopped = {'code': c, 'error': str(e)}; break
        except Exception as e: stopped = {'code': c, 'error': repr(e)}; break
        time.sleep(1.0)
    doc = {'date': a.date, 'rows': rows, 'errors': errs, 'stopped': stopped, 'fetched_at': datetime.datetime.now(ZoneInfo('Africa/Cairo')).isoformat(timespec='seconds')}
    json.dump(doc, open(a.out, 'w'), ensure_ascii=False)
    print(json.dumps({'codes_ok': len(rows), 'symbol_errors': len(errs), 'stopped': stopped}, ensure_ascii=False)); sys.exit(3 if stopped else 0)
if __name__ == '__main__': main()
