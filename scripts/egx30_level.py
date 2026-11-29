#!/usr/bin/env python3
"""egx30_level.py: delayed (15 min) EGX index levels from the TradingView scan -> egx30_level.json (repo root, never inside idx/). Standard library only.

Shape: {source, note, fetched_at_utc, session_date, indices:{EGX30:{level, chg, open, high, low, ut, date, mode, src}, EGX70EWI:{...}, EGX100EWI:{...}}}.
 - runs only inside the Cairo session (same rule as live_prices.py); otherwise exits 0 and leaves the file alone.
 - an index row needs update_mode delayed_streaming_900 or streaming, level > 0 and an update time; anything else is left out, never guessed.
 - EGX30 is required: without it the run exits 1 and the old file stays. The other two are optional.
 - level only, no history: the scan has none, and no index volume is stored (not a clean number to show). A level more than 12% from the stored EGX30 level is rejected (exit 1,
   old file stays), but only when the stored session_date is today or the previous session (at most 2 sessions old); an older stored level is replaced by the new value.
 - the file is rewritten only when a level changed or the old stamp is older than 12 minutes.
"""
import json, os, sys, time, urllib.request
from datetime import datetime, timezone, date, timedelta
from live_common import *

NAMES = ['EGX30', 'EGX70EWI', 'EGX100EWI']
COLS = ['close', 'change', 'open', 'high', 'low', 'volume', 'update_mode', 'update_time']

def fetch():
    body = json.dumps({'symbols': {'tickers': ['EGX:' + x for x in NAMES]}, 'columns': COLS}).encode()
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(SCAN_URL, data=body, headers={'Content-Type': 'text/plain', 'User-Agent': 'Mozilla/5.0'})
            j = json.load(urllib.request.urlopen(req, timeout=30))
            return {r['s'].split(':')[1]: r['d'] for r in j.get('data', [])}
        except Exception as e:
            last = e; time.sleep(3 * (attempt + 1))
    raise SystemExit('scanner failed: %s' % last)

def main():
    n = now_cairo()
    if phase(n, holidays()) != 'session':
        print('outside the session, nothing to do'); return
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    rows = fetch(); out = {}
    for k in NAMES:
        d = rows.get(k)
        if not d or not num(d[0]) or d[0] <= 0 or d[6] not in ('delayed_streaming_900', 'streaming') or not num(d[7]) or d[7] < 1e9: continue
        out[k] = {'level': round(float(d[0]), 2), 'chg': round(float(d[1]), 4) if num(d[1]) else None, 'open': d[2], 'high': d[3], 'low': d[4],
                  'ut': int(d[7]), 'mode': d[6], 'src': 'tv',
                  'date': datetime.fromtimestamp(d[7], timezone.utc).astimezone(n.tzinfo).strftime('%Y-%m-%d')}
    if 'EGX30' not in out: raise SystemExit('no EGX30 row, keeping the old file')
    p = os.environ.get('EGX30_OUT', 'egx30_level.json'); old = load_json(p, {}) or {}
    prev = ((old.get('indices') or {}).get('EGX30') or {}).get('level')
    hol = holidays(); today = n.strftime('%Y-%m-%d'); sd = str(old.get('session_date') or '')
    near = False
    if sd and sd <= today:
        k, d = 0, date.fromisoformat(sd)
        while d < date.fromisoformat(today) and k < 3:
            d += timedelta(days=1)
            if d.weekday() not in (4, 5) and d.isoformat() not in hol: k += 1
        near = k <= 1   # same day, or one session after the stored day (the previous session)
    if near and num(prev) and prev > 0 and abs(out['EGX30']['level'] / prev - 1) > 0.12: raise SystemExit('EGX30 moved more than 12% from the stored level, keeping the old file')
    age = 1e9
    try: age = (datetime.now(timezone.utc) - datetime.fromisoformat(old['fetched_at_utc'].replace('Z', '+00:00'))).total_seconds() / 60
    except Exception: pass
    lv = lambda o: {k: v.get('level') for k, v in (o or {}).items()}
    if lv(old.get('indices')) == lv(out) and age < 12: print('unchanged'); return
    write_json(p, {'source': 'https://scanner.tradingview.com/global/scan', 'note': 'delayed 15 minutes, single source, level only (no history)',
                   'fetched_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'session_date': n.strftime('%Y-%m-%d'), 'indices': out})
    print('updated: ' + ', '.join('%s %s' % (k, v['level']) for k, v in out.items()))

if __name__ == '__main__':
    main()
