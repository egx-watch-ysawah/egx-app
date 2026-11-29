#!/usr/bin/env python3
"""prelim_sparks.py: preliminary intraday sparks -> signals_prelim.json (separate from the confirmed signals_live_ledger.json).

Pilot scope: only the codes in CODES (one stock; rollout is a separate decision). Widen that list to roll out.
Rules mirror the ledger's two up rules, but fire on the delayed live price:
 - breakout60: live price > highest close of the previous 60 sessions, while the last official close is still at or below that level.
 - volspike:   volume so far today >= 3x the 20-session average volume, live price above the last close, and yesterday was not a spike.
States: 'مبدئية' (fired), 'رجعت تحت المستوى' (price back at or under the level), then at the close 'مؤكدة' (still holding) or 'ملغية' (not).
The app shows only مبدئية / رجعت تحت المستوى in the session and only ملغية after the close, and never counts any of them (the official ledger confirms later).
Inputs: live_prices.json (written by live_prices.py, must be from today and under 20 minutes old), idx/*.json and data.json bars.
After the close (Cairo 15:05 or later) the script asks the scanner for its own codes once, settles any open entry and stops.
The file is rewritten every run (the app hides a file whose generated_at is older than 20 minutes in session) and left alone outside the session.
Exit 1 means keep the old file.
"""
import copy, json, sys, urllib.request
from datetime import datetime, timedelta, timezone
from live_common import *

CODES = ['ORHD']
RULE_AR = {'breakout60': 'اختراق أعلى إقفال في 60 جلسة'}
BELOW, UP, DOWN_OUT, DONE_OK, DONE_NO = 'رجعت تحت المستوى', 'مبدئية', None, 'مؤكدة', 'ملغية'

def scan_codes(codes):
    body = json.dumps({'symbols': {'tickers': ['EGX:' + c for c in codes]}, 'columns': ['close', 'change', 'volume', 'update_mode']}).encode()
    req = urllib.request.Request(SCAN_URL, data=body, headers={'Content-Type': 'text/plain', 'User-Agent': 'Mozilla/5.0'})
    j = json.load(urllib.request.urlopen(req, timeout=30))
    return {r['s'].split(':')[1]: r['d'] for r in j.get('data', [])}

def names():
    out = {}
    for c in CODES:
        d = load_json('idx/%s.json' % c) or ((load_json('data.json', {}) or {}).get('stocks') or {}).get(c) or {}
        out[c] = d.get('name') or c
    return out

def evaluate(code, price, vol, bars, today):
    """Returns {rule: {level, ref, vol_ratio, fired}} for one code, or None when the history is too short."""
    h = history_before(bars, today)
    if len(h) < 61:
        return None
    ref = float(h[-1][4])
    level = max(float(b[4]) for b in h[-60:])
    avg20 = sum(float(b[5]) for b in h[-20:]) / 20
    prev_avg = sum(float(b[5]) for b in h[-21:-1]) / 20
    prev_ratio = float(h[-1][5]) / prev_avg if prev_avg > 0 else 0
    ratio = vol / avg20 if avg20 > 0 else 0
    return {
        'breakout60': {'level': level, 'ref': ref, 'ratio': ratio, 'fired': price > level and ref <= level},
        'volspike': {'level': None, 'ref': ref, 'ratio': ratio, 'fired': ratio >= 3 and price > ref and prev_ratio < 3},
    }

def main():
    n = now_cairo(); today = n.strftime('%Y-%m-%d'); ph = phase(n, holidays())
    if ph == 'off':
        print('off, nothing to do'); return
    bars = bars_by_code()
    old = load_json('signals_prelim.json', {}) or {}
    prev = {(e['code'], e['rule']): e for e in (old.get('entries') or [])} if old.get('session_date') == today else {}
    if ph == 'after':
        if prev and all(e.get('state') in (DONE_OK, DONE_NO) for e in prev.values()):
            print('already settled'); return
        if not prev and old.get('session_date') == today and old.get('settled'):
            print('already settled'); return
        rows = scan_codes(CODES)
        live = {c: {'price': float(d[0]), 'volume': d[2] if isinstance(d[2], (int, float)) else 0} for c, d in rows.items() if d and isinstance(d[0], (int, float)) and d[0] > 0}
        stamp = n
    else:
        lp = load_json('live_prices.json', {}) or {}
        try:
            at = datetime.fromisoformat(lp['fetched_at_utc'].replace('Z', '+00:00'))
        except Exception:
            raise SystemExit('live_prices.json has no stamp')
        if lp.get('session_date') != today or (datetime.now(timezone.utc) - at).total_seconds() > 20 * 60:
            raise SystemExit('live_prices.json is not from this session or is older than 20 minutes, keeping the old file')
        live = lp['prices']; stamp = at.astimezone(CAIRO)
    nm = names(); entries = copy.deepcopy(prev)
    for c in CODES:
        q = live.get(c)
        if not q or c in HOLD_OLD_CLOSE or c not in bars:
            continue
        ev = evaluate(c, q['price'], q.get('volume') or 0, bars[c], today)
        if not ev:
            continue
        ref = ev['breakout60']['ref']
        if guard(q['price'], None, ref) == 'bad':
            continue
        for rule, e in ev.items():
            key = (c, rule); cur = entries.get(key)
            lvl = e['level'] if e['level'] is not None else e['ref']
            holding = q['price'] > lvl and (rule == 'breakout60' or e['ratio'] >= 3)
            if cur is None:
                if not e['fired'] or ph == 'after':
                    continue
                cur = {'code': c, 'name_ar': nm[c], 'rule': rule, 'rule_ar': RULE_AR.get(rule) or ('حجم تداول %.1f مرة المتوسط في يوم صاعد' % e['ratio']),
                       'level': round(e['level'], 4) if e['level'] is not None else None, 'prev_close': round(e['ref'], 4),
                       'print_time': (stamp - timedelta(minutes=15)).isoformat(timespec='seconds'), 'state': UP}
            if cur['state'] in (DONE_OK, DONE_NO):
                entries[key] = cur; continue
            cur['live_price'] = round(q['price'], 4); cur['vol_ratio'] = round(e['ratio'], 2)
            if rule == 'volspike':
                cur['rule_ar'] = 'حجم تداول %.1f مرة المتوسط في يوم صاعد' % e['ratio']
            if ph == 'after':
                cur['state'] = DONE_OK if holding else DONE_NO
            else:
                cur['state'] = UP if holding else BELOW
            entries[key] = cur
    if ph == 'after':
        for k, e in entries.items():
            if e['state'] not in (DONE_OK, DONE_NO):
                e['state'] = DONE_NO   # no price at the close: not confirmed, so cancelled
    out = {'generated_at': stamp.isoformat(timespec='seconds'), 'session_date': today,
           'feed': {'source': 'TradingView scanner, delayed', 'delay_minutes': 15},
           'state_label_ar': 'شرارة مبدئية، مش مؤكدة لحد الإقفال', 'settled': ph == 'after',
           'entries': sorted(entries.values(), key=lambda e: (e['code'], e['rule']))}
    same = old.get('entries') == out['entries'] and old.get('session_date') == today and old.get('settled') == out['settled']
    if same and old.get('generated_at'):
        try:
            if (datetime.now(timezone.utc) - datetime.fromisoformat(old['generated_at']).astimezone(timezone.utc)).total_seconds() < 12 * 60:
                print('unchanged'); return
        except Exception:
            pass
    write_json('signals_prelim.json', out)
    print('written: %d entries (%s)' % (len(out['entries']), ph))

if __name__ == '__main__':
    main()
