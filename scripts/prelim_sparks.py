#!/usr/bin/env python3
"""prelim_sparks.py: preliminary intraday sparks (شرارة مبدئية) -> signals_prelim.json. Standard library only. Separate from the confirmed signals_live_ledger.json: never written there, never counted.

Two rules only, both on the CLOSE-based definitions of signals_gen.py (events_at), evaluated on the delayed live price instead of today's close:
 - breakout60: live price > highest close of the previous 60 sessions, and the last close was not itself above ITS previous-60 high (first fire only).
 - rsi30     : RSI14 (rsi_series of signals_gen.py) on the history plus the live price crosses under 30: last close >= 30, live price < 30.
No volspike and no locked combo: volume so far is partial and not final.
Which codes: every code in live_prices.json that has a reference close (has_ref) and at least 62 official bars. Nothing is guessed:
 - history must end on the session right before today; or, when live_prices.py marks the row ref_src 'tv', the TradingView close of that session (tv_close_rows.json) is appended as the last close;
 - the row must be dated today (a price that is still the previous close is not a trade of today), volume > 0, within 12% of the last close;
 - otherwise the code is skipped for the run.
Start: from 10:30 Cairo. Two-run rule: a fire is written only when two runs in a row see it (a newer scanner snapshot between them, so about 10 minutes apart).
Times: ut of a live_prices.json row is the time of the scanner SNAPSHOT, not the trade time (30/11 10:40: median 0.5 min before fetched_at_utc, 111 of 221 rows within 30 s); the price itself is 15 minutes delayed (delayed_streaming_900).
print_time = ut of the first hit (when the file first saw the delayed price), seen_at = ut of the latest run. Neither is a trade time. The UI text must say the price is 15 minutes late.
States: 'مبدئية' (fired and holding), 'رجعت تحت المستوى' (breakout60 back at or under the level), 'رجع فوق 30' (rsi30 back at 30 or above); it can return to 'مبدئية', and the first print_time is kept.
The file is rewritten every session run (the app hides a file whose generated_at is older than 30 minutes in session). Outside the session the file is left alone; after the close the official provisional list of signals_gen.py (15:20) takes over.
Inputs: live_prices.json (today's session, under 20 minutes old), idx/*.json and data.json bars, tv_close_rows.json. No network request.
Exit 1 means keep the old file. Env for tests: FAKE_NOW, SPARK_OUT (output path), SPARK_START (minutes after midnight, default 630).
"""
import copy, json, os, sys
from datetime import datetime, timedelta, timezone
from live_common import *

LOOK, MAX_MOVE, MIN_BARS = 60, 0.12, 62
START = int(os.environ.get('SPARK_START', '630'))
BREAK, RSI = 'breakout60', 'rsi30'
RULE_AR = {BREAK: 'اختراق أعلى إقفال في 60 جلسة', RSI: 'تشبع بيع (RSI تحت 30)'}
UP, BELOW_B, BELOW_R = 'مبدئية', 'رجعت تحت المستوى', 'رجع فوق 30'

def num(x): return isinstance(x, (int, float)) and not isinstance(x, bool)

def sessions_between(a, b, hol):
    from datetime import date
    x, y = date.fromisoformat(a), date.fromisoformat(b)
    n, d = 0, x + timedelta(days=1)
    while d <= y:
        if d.weekday() not in (4, 5) and d.isoformat() not in hol:
            n += 1
        d += timedelta(days=1)
    return n

def closes_for(h, row, tvr, tv_top, today, hol):
    """Official closes up to the last finished session (plus the TV close when live_prices.py used it as the reference), or None."""
    if not h or len(h) < MIN_BARS - 1:
        return None
    c = [float(b[4]) for b in h]
    last = str(h[-1][0])[:10]
    if row.get('ref_src') == 'tv':
        t = tvr.get(row['_code'])
        sd = str(row.get('ref_date') or '')
        if not (isinstance(t, dict) and str(t.get('session_date')) == sd == tv_top and isinstance(t.get('close'), (int, float)) and t['close'] > 0):
            return None
        if not (last < sd < today and sessions_between(sd, today, hol) == 1 and sessions_between(last, sd, hol) >= 1):
            return None
        return c + [float(t['close'])]
    if sessions_between(last, today, hol) != 1:
        return None
    return c

def evaluate(c, price):
    """c = closes up to the last finished session. -> {rule: {'fired', 'level', 'rsi'}}"""
    n = len(c)
    if n < MIN_BARS - 1:
        return None
    ref = c[-1]
    if abs(price / ref - 1) > MAX_MOVE:
        return None
    lvl, lvl_prev = max(c[-LOOK:]), max(c[-LOOK - 1:-1])
    r = rsi_series(c + [price])
    return {BREAK: {'fired': price > lvl and not (ref > lvl_prev), 'holding': price > lvl, 'level': lvl},
            RSI: {'fired': bool(r[-2] >= 30 and r[-1] < 30), 'holding': r[-1] < 30, 'level': None, 'rsi': r[-1]}}

def rsi_series(c):
    out, ag, al = [], 0.0, 0.0
    for i in range(len(c)):
        if i == 0: out.append(50.0); continue
        d = c[i] - c[i - 1]; g, l = max(d, 0), max(-d, 0)
        ag = ag * 13 / 14 + g / 14; al = al * 13 / 14 + l / 14
        out.append(50.0 if i < 14 else (100.0 if al == 0 else 100 - 100 / (1 + ag / al)))
    return out

def main():
    n = now_cairo(); today = n.strftime('%Y-%m-%d'); hol = holidays()
    if phase(n, hol) != 'session':
        print('outside the session, nothing to do'); return
    out_path = os.environ.get('SPARK_OUT', 'signals_prelim.json')
    lp = load_json('live_prices.json', {}) or {}
    try:
        at = datetime.fromisoformat(lp['fetched_at_utc'].replace('Z', '+00:00'))
    except Exception:
        raise SystemExit('live_prices.json has no stamp')
    if lp.get('session_date') != today or abs((datetime.now(timezone.utc) if not os.environ.get('FAKE_NOW') else n.astimezone(timezone.utc)) - at).total_seconds() > 20 * 60:
        raise SystemExit('live_prices.json is not from this session or is older than 20 minutes, keeping the old file')
    stamp = at.astimezone(CAIRO)
    bars = bars_by_code()
    _t = load_json('tv_close_rows.json', {}) or {}
    tvr, tv_top = _t.get('rows') or {}, str(_t.get('date') or '')
    names = {}
    for r in ((load_json('idx/index.json', {}) or {}).get('rows') or []):
        if isinstance(r, dict) and r.get('code'):
            names[r['code']] = r.get('name')
    for c, s in ((load_json('data.json', {}) or {}).get('stocks') or {}).items():
        if isinstance(s, dict) and s.get('name'): names.setdefault(c, s['name'])
    old = load_json(out_path, {}) or {}
    same_day = old.get('session_date') == today
    entries = {(e['code'], e['rule']): copy.deepcopy(e) for e in (old.get('entries') or [])} if same_day else {}
    pending = {tuple(k.split('|')): v for k, v in (old.get('pending') or {}).items()} if same_day else {}
    new_pending, skipped = {}, {}
    started = n.hour * 60 + n.minute >= START
    checked = 0
    for code, row in sorted((lp.get('prices') or {}).items()):
        if code in HOLD_OLD_CLOSE or not isinstance(row, dict) or not row.get('has_ref') or code not in bars:
            continue
        price, ut = row.get('price'), row.get('ut')
        if not (num(price) and price > 0 and num(ut) and (row.get('volume') or 0) > 0):
            skipped[code] = 'no_price_time_or_volume'; continue
        if row.get('date') != today:
            skipped[code] = 'price_not_from_today'; continue
        c = closes_for(history_before(bars[code], today), dict(row, _code=code), tvr, tv_top, today, hol)
        if c is None:
            skipped[code] = 'history_not_ready'; continue
        ev = evaluate(c, float(price))
        if not ev:
            skipped[code] = 'move_over_12_pct_or_short'; continue
        checked += 1
        for rule, e in ev.items():
            key = (code, rule); cur = entries.get(key)
            if cur is not None:      # already shown today: update the state, keep the first print time
                cur['live_price'] = round(float(price), 4); cur['seen_at'] = datetime.fromtimestamp(ut, timezone.utc).astimezone(CAIRO).isoformat(timespec='seconds')
                cur['state'] = UP if e['holding'] else (BELOW_B if rule == BREAK else BELOW_R)
                if rule == RSI: cur['rsi'] = round(e['rsi'], 1)
                continue
            if not (e['fired'] and started):
                continue
            first = pending.get(key)
            if first and ut > first['ut'] and first['n'] >= 1:      # second run in a row with a newer price time
                entry = {'code': code, 'name_ar': names.get(code) or code, 'rule': rule, 'rule_ar': RULE_AR[rule], 'level': round(e['level'], 4) if e['level'] is not None else None,
                         'prev_close': round(c[-1], 4), 'live_price': round(float(price), 4), 'print_time': datetime.fromtimestamp(first['ut'], timezone.utc).astimezone(CAIRO).isoformat(timespec='seconds'),
                         'seen_at': datetime.fromtimestamp(ut, timezone.utc).astimezone(CAIRO).isoformat(timespec='seconds'), 'state': UP}
                if rule == RSI: entry['rsi'] = round(e['rsi'], 1)
                entries[key] = entry
            elif first and ut <= first['ut']:
                new_pending[key] = first                              # same print as before: not a second look yet
            else:
                new_pending[key] = {'ut': ut, 'n': 1}                 # first look
    out = {'generated_at': stamp.isoformat(timespec='seconds'), 'session_date': today,
           'feed': {'source': 'TradingView scanner, delayed', 'delay_minutes': 15},
           'state_label_ar': 'شرارة مبدئية، مش مؤكدة لحد الإقفال', 'settled': False, 'rules': [BREAK, RSI], 'start_cairo': '%02d:%02d' % divmod(START, 60), 'checked': checked,
           'entries': sorted(entries.values(), key=lambda e: (e['code'], e['rule'])),
           'pending': {'|'.join(k): v for k, v in sorted(new_pending.items())}}
    same = old.get('entries') == out['entries'] and old.get('pending') == out['pending'] and same_day
    if same and old.get('generated_at'):
        try:
            if (n.astimezone(timezone.utc) - datetime.fromisoformat(old['generated_at']).astimezone(timezone.utc)).total_seconds() < 12 * 60:
                print('unchanged'); return
        except Exception:
            pass
    write_json(out_path, out)
    print('written: %d entries, %d pending, %d codes checked, %d skipped' % (len(out['entries']), len(new_pending), checked, len(skipped)))

if __name__ == '__main__':
    main()
