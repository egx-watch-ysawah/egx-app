#!/usr/bin/env python3
"""prelim_bar.py (v4): PRELIMINARY daily bar from the TradingView scan -> prelim_bars.json. Standard library only.

Why: when the official Starta bar has not arrived (Starta 429, nightly refresh did not run) the app has no bar for the day.
This file holds a clearly labelled stand-in. It never touches idx/*.json or data.json, so official data is never overwritten.
A wrong candle is worse than none, so every check below skips a row instead of guessing.
Rules:
 - build only on a trading day (Sun-Thu, not a holiday) at or after 15:30 Cairo, the settlement. The exchange session ends 14:30 (feed.ts) and the scan is
   15 minutes late, so the final values are in by about 14:45; 15:20 leaves margin. Earlier it only does the cleanup below.
 - cleanup (always, FIRST, before any scan or guard, so an exit 1 never leaves stale bars): record prelim-vs-official close differences in
   prelim_health.json, then drop a prelim bar once idx/CODE.json has an official bar for that date or later, and drop bars older than 5 sessions.
 - one POST to the same /global/scan endpoint as live_prices.py, columns time, update_time, open, high, low, close, volume, change, update_mode.
   `time` is the daily bar's open time (10:00 Cairo of the trading day); its Cairo date must be today, else the row is skipped (bar_not_today).
 - a bar is kept only if: update_mode is delayed_streaming_900 or streaming; the Cairo date of `time` and of `update_time` is today;
   0<l<=min(o,c)<=max(o,c)<=h; status is not not_trading_yet / no_trades_in_data / halted / dormant / feed_lag / temporary_listing_sme;
   the code is not in HOLD_OLD_CLOSE; |change|<=10.5 (as live_prices.py); not a par row; volume > 0 (else skipped, reason no_volume);
   not identical to the last official bar; no official bar for today exists yet. Every stock is treated the same, the six portfolio stocks too.
 - scan-level guard: if more than 90% of the rows that have official history equal the previous official candle (o,h,l,c), the whole scan is
   treated as stale: no bars are written, a ::warning:: annotation is printed and the run exits 0, because a stale scan at that hour is an
   expected state and a red run for it trains everyone to ignore red (it was red at 16:04 on 9 and 10 Dec 2026 and nothing was told).
   A genuine failure still exits 1: the scanner not answering, or fewer than 80% of the expected bars valid.
 - auction share is a WARNING, never a gate (a silent wait would leave no candle with no visible cause). Written to prelim_bars.json as auction_late / auction_total,
   auction_share (rows with update_time at or after 14:29, includes the post-close batch) and auction_share_ex_batch (rows updated 14:29 to 14:59, the real figure).
   Every run that reaches the scan is logged in prelim_health.json runs[] with its outcome (built, unchanged, stale_scan, incomplete) and low_share.
 - volume after the close is not guaranteed final: the file says volume_preliminary true; the app must not compare it with averages.
 - data minimum: a code with official history gets [date,o,h,l,c,v,ut]; a code with none gets a single point [date,null,null,null,c,v,ut] (listed in point_only). ut = the scan's update_time (epoch seconds).
 - the app must (a) show it only as a labelled preliminary candle or point, (b) NOT feed it to flow, volume or indicator calculations,
   (c) hide it as soon as an official bar with the same date exists.
 - incomplete run (fewer than 80% of the expected codes valid, or the request fails): exit 1, the old file stays (already cleaned).
Env for tests: FAKE_NOW (ISO with offset), PRELIM_SCAN_FILE (JSON {"rows": {CODE: [time, update_time, open, high, low, close, volume, change, update_mode]}}),
PRELIM_OUT, PRELIM_HEALTH.
"""
import collections, glob, json, os, re, sys, time, urllib.request
from datetime import datetime, timezone, date, timedelta
from live_common import *

BUILD_AFTER = 15 * 60 + 30       # Cairo minutes - THE SETTLEMENT, not the 15:20 margin it used to be.
# 29 December 2026: a dispatch at 15:20:30 built its scan at 15:20:43, ten minutes before the 15:30 settlement, so
# every row in it was the last price traded rather than the close. close-build refused it in its own words -
# «the scan was built before the settlement, so its rows are the last price traded and not the close» - and the
# whole session failed to publish. A 15:20 gate was margin over the exchange close (14:30) and the feed's 15-minute
# lag, but the thing this file has to produce is a SETTLED scan, and only 15:30 can say that. The gate now refuses
# exactly the scan the next step will refuse, instead of refusing a minute earlier than it needs to.
KEEP_SESSIONS = 5
MAX_CHG = 10.5
STALE_SHARE = 0.9
AUCTION_DONE = 14 * 60 + 29       # Cairo minutes. Measured 29/11: the last update of every traded stock is 14:25 to 14:29 (none at 14:30 or later), so 14:29 is the latest time a traded row can show.
BATCH_FROM = 15 * 60              # rows stamped at or after 15:00 are one post-close batch (29/11: 44 rows at 15:24:42), not a sign that the auction is in
WARN_AUCTION_SHARE = 0.25         # WARNING only (nothing is blocked): logged when the share of kept rows updated in 14:29-14:59 is under this
NO_TRADE_STATUS = ('not_trading_yet', 'no_trades_in_data', 'halted', 'dormant', 'feed_lag', 'temporary_listing_sme')
COLS = ['time', 'update_time', 'open', 'high', 'low', 'close', 'volume', 'change', 'update_mode']
PB_DIR = 'studies_rest/studies_rest/pb'
NOT_EXPECTED = ('old_close_hold', 'official_bar_exists')

def fetch(codes):
    f = os.environ.get('PRELIM_SCAN_FILE')
    if f:
        return json.load(open(f))['rows']
    rows = {}
    for i in range(0, len(codes), 100):
        body = json.dumps({'symbols': {'tickers': ['EGX:' + c for c in codes[i:i + 100]]}, 'columns': COLS}).encode()
        last = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(SCAN_URL, data=body, headers={'Content-Type': 'text/plain', 'User-Agent': 'Mozilla/5.0'})
                j = json.load(urllib.request.urlopen(req, timeout=30))
                for r in j.get('data', []):
                    rows[r['s'].split(':')[1]] = r['d']
                break
            except Exception as e:
                last = e; time.sleep(3 * (attempt + 1))
        else:
            raise SystemExit('scanner failed: %s' % last)
    return rows

def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)

def cairo_date(ts):
    return datetime.fromtimestamp(ts, CAIRO).strftime('%Y-%m-%d') if num(ts) else None

def sessions_after(d0, d1, hol):
    n, d = 0, date.fromisoformat(d0) + timedelta(days=1)
    while d <= date.fromisoformat(d1):
        if d.weekday() not in (4, 5) and d.isoformat() not in hol:
            n += 1
        d += timedelta(days=1)
    return n

def judge(c, r, today, last, status):
    """-> ('ok', [o,h,l,c,v]) or ('skip', reason)."""
    if c in HOLD_OLD_CLOSE: return 'skip', 'old_close_hold'
    st = (status.get(c) or {}).get('status')
    if st in NO_TRADE_STATUS: return 'skip', 'status_' + st
    if not r: return 'skip', 'no_scan_row'
    t, ut, o, h, l, cl, v, chg, um = (list(r) + [None] * 9)[:9]
    if um not in ('delayed_streaming_900', 'streaming'): return 'skip', 'update_mode'
    if cairo_date(t) != today or cairo_date(ut) != today: return 'skip', 'bar_not_today'
    if not all(num(x) and x > 0 for x in (o, h, l, cl)): return 'skip', 'bad_values'
    if not (l <= min(o, cl) and max(o, cl) <= h): return 'skip', 'ohlc_invalid'
    vol = int(v) if num(v) and v > 0 else 0
    if o == h == l == cl and vol == 0: return 'skip', 'par_row'
    if vol == 0: return 'skip', 'no_volume'
    if num(chg) and abs(chg) > MAX_CHG: return 'skip', 'chg_over_%s' % MAX_CHG
    if last and str(last[0]) < today and [o, h, l, cl, vol] == [last[1], last[2], last[3], last[4], last[5]]: return 'skip', 'same_as_last_official'
    return 'ok', [round(float(o), 4), round(float(h), 4), round(float(l), 4), round(float(cl), 4), vol, int(ut)]

def update_health(old, bars, path):
    """For every prelim bar whose official bar is now in idx/data: record prelim close vs official close, per date, per code."""
    h = load_json(path, {}) or {}
    days = h.get('days') or {}
    for c, lst in (old.get('bars') or {}).items():
        for b in lst:
            off = next((x for x in (bars.get(c) or []) if str(x[0]) == str(b[0])), None)
            if off and num(b[4]) and num(off[4]) and off[4] > 0:
                vd = round((b[5] / off[5] - 1) * 100, 2) if num(b[5]) and num(off[5]) and off[5] > 0 else None
                days.setdefault(str(b[0]), {'codes': {}})['codes'][c] = [b[4], off[4], round((b[4] / off[4] - 1) * 100, 3), b[5], off[5], vd, b[6] if len(b) > 6 else None]
    for dt in sorted(days)[:-60]:
        del days[dt]
    for dt, e in days.items():
        d = [abs(v[2]) for v in e['codes'].values()]
        e['compared'] = len(d); e['share_above_0_5pct'] = round(sum(1 for x in d if x > 0.5) / len(d), 4) if d else None
        e['max_abs_diff_pct'] = max(d) if d else None
        e['max_code'] = max(e['codes'], key=lambda k: abs(e['codes'][k][2])) if d else None
        vv = {k: abs(v[5]) for k, v in e['codes'].items() if len(v) > 5 and v[5] is not None}
        e['volume_compared'] = len(vv); e['share_volume_diff_above_10pct'] = round(sum(1 for x in vv.values() if x > 10) / len(vv), 4) if vv else None
        e['max_abs_volume_diff_pct'] = max(vv.values()) if vv else None; e['max_volume_code'] = max(vv, key=vv.get) if vv else None
    if days != (h.get('days') or {}):
        write_json(path, {**h, 'note': 'prelim vs official close and volume, per day, when the official bar arrived. diff = prelim/official - 1 in percent. codes[c] = [prelim_close, official_close, close_diff, prelim_volume, official_volume, volume_diff, prelim_update_time_epoch].', 'days': days})
        print('health log updated: %s' % ', '.join('%s %d codes' % (k, v['compared']) for k, v in sorted(days.items())[-3:]))

def log_run(path, rec):
    h = load_json(path, {}) or {}
    runs = (h.get('runs') or []) + [rec]
    h['runs'] = runs[-200:]
    h.setdefault('days', {})
    write_json(path, h)

def main():
    n = now_cairo(); today = n.strftime('%Y-%m-%d'); hol = holidays()
    out_path = os.environ.get('PRELIM_OUT', 'prelim_bars.json')
    health_path = os.environ.get('PRELIM_HEALTH', 'prelim_health.json')
    bars = bars_by_code()
    old = load_json(out_path, {}) or {}
    update_health(old, bars, health_path)
    kept = {}
    for c, lst in (old.get('bars') or {}).items():
        lastd = str(bars[c][-1][0]) if c in bars else ''
        keep = [b for b in lst if str(b[0]) > lastd and sessions_after(str(b[0]), today, hol) <= KEEP_SESSIONS] if lst else []
        if keep: kept[c] = keep
    if kept != (old.get('bars') or {}):
        old['bars'] = kept; old['count'] = len(kept); old['cleaned_at_cairo'] = n.isoformat(timespec='seconds')
        if not kept: old['skipped'] = {}; old['no_volume'] = []; old['point_only'] = []
        write_json(out_path, old); print('cleanup: %d codes keep a prelim bar' % len(kept))
    trading_day = n.weekday() not in (4, 5) and today not in hol
    if not trading_day or n.hour * 60 + n.minute < BUILD_AFTER:
        print('too early or not a trading day, no build'); return
    status = {x.get('code'): x for x in ((load_json('stock_status.json', {}) or {}).get('stocks') or []) if isinstance(x, dict)}
    codes = set()
    for p in glob.glob(PB_DIR + '/*.json'):
        c = os.path.basename(p)[:-5]
        if re.fullmatch(r'[A-Z0-9]+', c): codes.add(c)
    codes = sorted(codes | set(bars))
    rows = fetch(codes)
    # scan-level stale guard: rows that have official history and equal the previous official candle
    hist = [(c, rows[c]) for c in codes if c in bars and rows.get(c) and all(num(x) for x in rows[c][2:6])]
    same = [c for c, r in hist if [r[2], r[3], r[4], r[5]] == [bars[c][-1][1], bars[c][-1][2], bars[c][-1][3], bars[c][-1][4]]]
    if len(hist) >= 20 and len(same) > STALE_SHARE * len(hist):
        log_run(health_path, {'built_at_cairo': n.isoformat(timespec='seconds'), 'date': today, 'outcome': 'stale_scan', 'same': len(same), 'with_history': len(hist)})
        # A stale scan at this hour is an expected state, not a failure: the exchange's own scan is still carrying the
        # previous official candle. This used to raise, which turned a red run into a normal afternoon and hid the real
        # failures beside it - on 9 and 10 Dec 2026 it was red at 16:04 both days and nothing was told. Exit 0 with a
        # warning annotation; a genuine failure (the scanner not answering, or a scan incomplete) still exits 1.
        print('::warning::stale scan at %s Cairo: %d of %d rows with history still equal the previous official candle, no bars written. Expected when the scan has not refreshed yet; nothing is broken and this run is not an error.' % (n.isoformat(timespec='seconds'), len(same), len(hist)))
        return
    new, skipped = {}, {}
    for c in codes:
        if any(str(x[0]) == today for x in (bars.get(c) or [])):
            skipped[c] = 'official_bar_exists'; continue
        res = judge(c, rows.get(c), today, bars[c][-1] if c in bars else None, status)
        if res[0] == 'skip': skipped[c] = res[1]; continue
        o, h, l, cl, v, ut = res[1]
        new[c] = [today, o, h, l, cl, v, ut] if c in bars else [today, None, None, None, cl, v, ut]
    expect = [c for c in codes if skipped.get(c) not in NOT_EXPECTED and not str(skipped.get(c, '')).startswith('status_')]
    if len(new) < 0.8 * len(expect) and not os.environ.get('PRELIM_SCAN_FILE'):
        log_run(health_path, {'built_at_cairo': n.isoformat(timespec='seconds'), 'date': today, 'outcome': 'incomplete', 'valid': len(new), 'expected': len(expect)})
        raise SystemExit('incomplete (%d valid of %d expected), keeping the old file' % (len(new), len(expect)))
    mins = lambda b: datetime.fromtimestamp(b[6], CAIRO).hour * 60 + datetime.fromtimestamp(b[6], CAIRO).minute
    late = sum(1 for b in new.values() if mins(b) >= AUCTION_DONE)
    late_ex = sum(1 for b in new.values() if AUCTION_DONE <= mins(b) < BATCH_FROM)
    batch = sum(1 for b in new.values() if mins(b) >= BATCH_FROM)
    share = round(late / len(new), 4) if new else 0.0
    share_ex = round(late_ex / len(new), 4) if new else 0.0
    low = bool(new) and share_ex < WARN_AUCTION_SHARE
    if low: print('WARNING: only %d of %d rows (%.0f%%) updated between 14:29 and 14:59 (%d more carry a post-close batch stamp)' % (late_ex, len(new), share_ex * 100, batch))
    allbars = {c: [b for b in lst if str(b[0]) != today] for c, lst in kept.items()}
    for c, b in new.items():
        allbars.setdefault(c, []).append(b)
    allbars = {c: sorted(v, key=lambda b: b[0]) for c, v in allbars.items() if v}
    obj = {'preliminary': True, 'volume_preliminary': True, 'source': SCAN_URL,
           'note': 'PRELIMINARY stand-in built from the delayed TradingView scan. Not the official EGX close; volume is not final either. Replaced by the official Starta bar (idx/CODE.json) when it arrives. Not for flow, volume or indicator calculations.',
           'date': today, 'built_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'built_at_cairo': n.isoformat(timespec='seconds'),
           'count': len(new), 'auction_total': len(new), 'auction_late': late, 'auction_batch_rows': batch, 'auction_share': share, 'auction_share_ex_batch': share_ex, 'auction_warning': low,
           'auction_share_rule': 'auction_share = bars with update_time at or after 14:29 Cairo, includes a post-close batch stamp; auction_share_ex_batch = bars updated 14:29 to 14:59. Warning only.', 'with_official_history': sum(1 for c in new if c in bars),
           'point_only': sorted(c for c in new if c not in bars), 'no_volume': sorted(c for c, r in skipped.items() if r == 'no_volume'),
           'skipped_by_reason': dict(collections.Counter(skipped.values())), 'skipped': skipped, 'bars': allbars}
    rec = {'built_at_cairo': n.isoformat(timespec='seconds'), 'date': today, 'count': len(new), 'auction_late': late, 'auction_batch_rows': batch, 'auction_share': share, 'auction_share_ex_batch': share_ex, 'low_share': low}
    if old.get('bars') == allbars and old.get('skipped') == skipped and old.get('date') == today:
        log_run(health_path, dict(rec, outcome='unchanged')); print('unchanged'); return
    log_run(health_path, dict(rec, outcome='built'))
    write_json(out_path, obj)
    print('built %s: %d bars (%d with official history, %d point only), %d skipped' % (today, len(new), obj['with_official_history'], len(obj['point_only']), len(skipped)))

if __name__ == '__main__':
    main()
