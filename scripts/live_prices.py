#!/usr/bin/env python3
"""live_prices.py: delayed (15 min) TradingView quotes for every app code -> live_prices.json.

Shape the app reads (livepx.ts): {source, note, fetched_at_utc, count, missing[], rejected[], prices:{CODE:{price, chg, chg_abs, prev, volume}}}.
Rules:
 - runs only inside the Cairo session (Sun-Thu 10:00-14:50, not on a holiday); otherwise exits 0 and leaves the file alone.
 - one POST to the /global/scan endpoint for all codes; a row needs update_mode delayed_streaming_900 or streaming and price > 0.
 - sanity guard identical to the UI: a price more than 12% from the reference close is dropped (listed in rejected[]); a feed prev
   that disagrees with our close is kept but listed in prev_mismatch[] (the UI then shows price only).
 - the five HOLD_OLD_CLOSE codes are not written (the UI ignores them anyway).
 - incomplete run (fewer than 90% of codes priced, or the request fails): exit 1, the old file stays.
 - the file is rewritten only when a price changed or the old stamp is older than 12 minutes (the app calls a stamp over 20 minutes old stale).
"""
import json, sys, time, urllib.request
from datetime import datetime, timezone
from live_common import *

def fetch(codes):
    rows = {}
    for i in range(0, len(codes), 100):
        chunk = codes[i:i + 100]
        body = json.dumps({'symbols': {'tickers': ['EGX:' + c for c in chunk]}, 'columns': ['close', 'change', 'volume', 'update_mode']}).encode()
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

def main():
    n = now_cairo()
    if phase(n, holidays()) != 'session':
        print('outside the session, nothing to do'); return
    today = n.strftime('%Y-%m-%d')
    bars = bars_by_code()
    codes = sorted(bars)
    rows = fetch(codes)
    prices, missing, rejected, mism = {}, [], [], []
    for c in codes:
        d = rows.get(c)
        if c in HOLD_OLD_CLOSE:
            continue
        if not d or not isinstance(d[0], (int, float)) or d[0] <= 0 or not isinstance(d[1], (int, float)) or d[3] not in ('delayed_streaming_900', 'streaming'):
            missing.append(c); continue
        price, chg, vol = float(d[0]), float(d[1]), d[2] if isinstance(d[2], (int, float)) else 0
        prev = price / (1 + chg / 100)
        h = history_before(bars[c], today)
        ref = float(h[-1][4]) if h else None
        g = guard(price, prev, ref)
        if g == 'bad':
            rejected.append(c); continue
        if g == 'noPrev':
            mism.append(c)
        prices[c] = {'price': round(price, 4), 'chg': round(chg, 4), 'chg_abs': round(price - prev, 4), 'prev': round(prev, 4), 'volume': int(vol)}
    need = len([c for c in codes if c not in HOLD_OLD_CLOSE])
    if len(prices) < 0.9 * need:
        raise SystemExit('incomplete (%d of %d priced), keeping the old file' % (len(prices), need))
    old = load_json('live_prices.json', {}) or {}
    age = 1e9
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(old['fetched_at_utc'].replace('Z', '+00:00'))).total_seconds() / 60
    except Exception:
        pass
    if old.get('prices') == prices and age < 12:
        print('unchanged'); return
    write_json('live_prices.json', {
        'source': 'https://scanner.tradingview.com/global/scan', 'note': 'delayed 15 minutes, single source, not real-time',
        'fetched_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'session_date': today,
        'count': len(prices), 'missing': missing, 'rejected': rejected, 'prev_mismatch': mism, 'prices': prices})
    print('updated: %d priced, %d missing, %d rejected, %d prev mismatch' % (len(prices), len(missing), len(rejected), len(mism)))

if __name__ == '__main__':
    main()
