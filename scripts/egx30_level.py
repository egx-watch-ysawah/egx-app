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
COLS = ['close', 'change', 'open', 'high', 'low', 'volume', 'update_mode', 'update_time', 'last_bar_update_time']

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

def level_entry(d, read, tz):
    """One entry from one scanner row. None when the row is not usable, never a guess.

    date, as_of and kind all come from the scanner's own tick, never from the time the level last moved: "a new tick at
    the same level" and "no new tick" are different facts (QA 7 Dec 2026). as_of is that tick in Cairo time; kind is
    'close' when it is at or after the 14:30 close and 'live' inside the session. ONE RULE FOR EVERY ENTRY, so a level
    whose last tick never reached the close cannot be read as a close: on 21 December 2026 EGX30's tick stopped at 14:15
    while EGX70EWI and EGX100EWI reached 14:30, and nothing in the file said so."""
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    stamp = next((x for x in ((d[8] if len(d) > 8 else None), d[7] if len(d) > 7 else None) if num(x) and x >= 1e9), None)
    if not num(d[0]) or d[0] <= 0 or d[6] not in ('delayed_streaming_900', 'streaming') or stamp is None:
        return None
    tick = datetime.fromtimestamp(int(d[7]) if len(d) > 7 and num(d[7]) and d[7] >= 1e9 else stamp, timezone.utc).astimezone(tz)
    close_at = tick.replace(hour=14, minute=30, second=0, microsecond=0)
    return {'level': round(float(d[0]), 2), 'chg': round(float(d[1]), 4) if num(d[1]) else None, 'open': d[2], 'high': d[3], 'low': d[4],
            'ut': read, 'scanner_update_time': int(d[7]) if len(d) > 7 and num(d[7]) and d[7] >= 1e9 else None, 'mode': d[6], 'src': 'tv',
            'date': tick.strftime('%Y-%m-%d'), 'as_of': tick.isoformat(timespec='seconds'),
            'kind': 'close' if tick >= close_at else 'live'}


def main():
    n = now_cairo()
    ph = phase(n, holidays())
    if ph != 'session' and not (ph == 'after' and os.environ.get('INDEX_CLOSE_PASS') == '1'):   # close-build sets INDEX_CLOSE_PASS=1: one read after 15:30 on a trading day, so the index shows the close
        print('outside the session, nothing to do'); return
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    rows = fetch(); out = {}
    for k in NAMES:
        d = rows.get(k)
        if not d: continue
        # Neither scanner stamp is a read time for EGX30 (30/11: update_time frozen at 10:08:09 while the level moved; last_bar_update_time ran 22 min behind at 10:50 after being current at 10:38).
        # So ut is OUR read time (the run's clock), taken only when a value moved; the scanner stamps are only a validity check (a valid epoch must be present).
        read = int(n.timestamp())
        e = level_entry(d, read, n.tzinfo)
        if e is None: continue
        out[k] = e
        continue

    if 'EGX30' not in out: raise SystemExit('no EGX30 row, keeping the old file')
    p = os.environ.get('EGX30_OUT', 'egx30_level.json'); old = load_json(p, {}) or {}
    prev = ((old.get('indices') or {}).get('EGX30') or {}).get('level')
    # Per index: when level, chg, open, high and low are exactly the stored ones, keep the stored ut and date (it ages, so the app marks the index stale);
    # when a value moved, ut is this run's read time. ut never goes back: it is at least the stored one.
    for k, v in out.items():
        o = (old.get('indices') or {}).get(k) or {}
        if o and num(o.get('ut')):
            if all(o.get(f) == v.get(f) for f in ('level', 'chg', 'open', 'high', 'low')):
                v['ut'] = o['ut']   # ut stays the time the level last moved; the date keeps following the scanner's tick, not ut
            elif v['ut'] < o['ut']:
                v['ut'] = o['ut']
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
    if lv(old.get('indices')) == lv(out) and age < 12 and 'times_note' in old: print('unchanged'); return
    # THE FILE'S DATE COMES FROM THE VALUES IN IT, NOT FROM THE CLOCK THAT WROTE IT (main, 24 December 2026). Until now
    # session_date was n.strftime(today): at 10:00 on the 24th the loop wrote session_date 2026-12-24 over three indices
    # whose own date still said 2026-12-23 and whose ut was yesterday's tick. The reader was saved only because the page
    # dates the level from the index's own date - a coincidence of rendering, not a guarantee. So the session is the
    # newest date the indices carry: while the scanner has not printed today, this file says the 23rd and means it, and
    # when today's values arrive it says the 24th. `phase` still speaks for the clock, because the session being open is
    # a fact about the clock and not about these numbers.
    _dates = [str((v or {}).get('date') or '') for v in out.values()]
    _vdate = max([d for d in _dates if len(d) == 10 and d[4] == '-' and d[7] == '-'] or [today])
    write_json(p, {'source': 'https://scanner.tradingview.com/global/scan', 'note': 'delayed 15 minutes, single source, level only (no history)', 'times_note': 'fetched_at_utc = the last read of the scanner; ut = our read time of the last level change (kept while the level does not move); scanner_update_time = the tick the scanner reports for that index; the scanner runs about 15 minutes behind and its indices tick less often than that, so the tick sits at or before our read and never after the close (14:30 Cairo). A read taken mid-session carries that earlier tick',
                   'fetched_at_utc': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'session_date': _vdate, 'phase': ph, 'indices': out})
    print('updated: ' + ', '.join('%s %s' % (k, v['level']) for k, v in out.items()))

if __name__ == '__main__':
    main()
