#!/usr/bin/env python3
"""intraday_votes.py: the five technical votes computed on the delayed live price -> signals_votes_intraday.json.

Same definitions as mkdata.py votes() and egx.ind() (RSI14 and EMA via ewm adjust=False, SMA50/200, 20-session volume average
shifted one day), re-implemented in plain Python so the job needs no pip install. Today's bar = last official close history
plus one synthetic bar (close = live price, volume = volume so far).
Pilot scope: only INTRADAY_CODES (same as the UI constant). Reads live_prices.json (must be today's session and under 20 minutes old).
Outside the session the file is left alone. Exit 1 keeps the old file. 12% guard as in the UI; price_anomaly rows are flagged, not scored.
The volume vote is partial by nature (volume so far vs a full-session average); the file says so through vol_ratio.
"""
import copy, json
from datetime import datetime, timezone
from live_common import *

INTRADAY_CODES = ['ORHD']

def ewm(xs, alpha, seed=None):
    out, p = [], None
    for x in xs:
        p = x if p is None else alpha * x + (1 - alpha) * p
        out.append(p)
    return out

def votes_at(closes, vols):
    """Votes for the LAST element. Needs 201+ closes."""
    n = len(closes)
    if n < 201:
        return None, None
    d = [None] + [closes[i] - closes[i - 1] for i in range(1, n)]
    up = ewm([0.0] + [max(x, 0) for x in d[1:]], 1 / 14); dn = ewm([0.0] + [max(-x, 0) for x in d[1:]], 1 / 14)
    # pandas ewm skips the first NaN diff, so the series starts at index 1
    up = ewm([max(x, 0) for x in d[1:]], 1 / 14); dn = ewm([max(-x, 0) for x in d[1:]], 1 / 14)
    rsi = 100 - 100 / (1 + up[-1] / dn[-1]) if dn[-1] > 0 else 100.0
    e12, e26 = ewm(closes, 2 / 13), ewm(closes, 2 / 27)
    macd = [a - b for a, b in zip(e12, e26)]; sig = ewm(macd, 2 / 10)
    sma50 = sum(closes[-50:]) / 50; sma200 = sum(closes[-200:]) / 200
    vavg = sum(vols[-21:-1]) / 20
    v = {'trend': int(closes[-1] > sma200), 'mid': int(closes[-1] > sma50), 'macd': int(macd[-1] > sig[-1]),
         'rsi': int(40 <= rsi <= 70), 'vol': int(vols[-1] > vavg and closes[-1] > closes[-2])}
    return v, (vols[-1] / vavg if vavg > 0 else None)

def main():
    n = now_cairo(); today = n.strftime('%Y-%m-%d')
    if phase(n, holidays()) != 'session':
        print('outside the session, nothing to do'); return
    lp = load_json('live_prices.json', {}) or {}
    try:
        at = datetime.fromisoformat(lp['fetched_at_utc'].replace('Z', '+00:00'))
    except Exception:
        raise SystemExit('live_prices.json has no stamp')
    if lp.get('session_date') != today or (datetime.now(timezone.utc) - at).total_seconds() > 20 * 60:
        raise SystemExit('live_prices.json is not from this session or is older than 20 minutes, keeping the old file')
    bars = bars_by_code(); stocks = []; as_of = None
    for c in INTRADAY_CODES:
        if c not in bars or c in HOLD_OLD_CLOSE:
            continue
        h = history_before(bars[c], today)
        if len(h) < 201:
            continue
        closes = [float(b[4]) for b in h]; vols = [float(b[5]) for b in h]
        as_of = h[-1][0]
        ref = closes[-1]
        s = {'code': c, 'name_ar': (load_json('idx/%s.json' % c) or ((load_json('data.json', {}) or {}).get('stocks') or {}).get(c) or {}).get('name') or c, 'prev_close': ref}
        vc, _ = votes_at(closes, vols); s['votes_at_close'] = vc
        q = lp['prices'].get(c)
        if not q:
            s['no_live_price'] = True
        elif guard(q['price'], None, ref) == 'bad':
            s['price_anomaly'] = True
        elif q.get('date') and q['date'] != today:
            # a price whose own update date is not today is not today's print: it carries its date and no change,
            # never a zero change, which would read as a claim that the stock did not move (QA 7 Dec 2026: ORHD)
            s.update(price=q['price'], price_date=q['date'], stale=True)
        else:
            vn, ratio = votes_at(closes + [float(q['price'])], vols + [float(q.get('volume') or 0)])
            s.update(price=q['price'], chg_pct=round((q['price'] / ref - 1) * 100, 2), votes=vn,
                     flipped=[k for k in vn if vn[k] != vc[k]], vol_ratio=round(ratio, 2) if ratio else None,
                     vol_ratio_label_ar='من متوسط جلسة كاملة')
        stocks.append(s)
    out = {'generated_at': at.astimezone(CAIRO).isoformat(timespec='seconds'), 'session_date': today, 'as_of_close': as_of,
           'feed': {'source': 'TradingView scanner, delayed', 'delay_minutes': 15}, 'stale': any(x.get('stale') for x in stocks), 'stale_threshold_minutes': 20, 'stocks': stocks}
    old = load_json('signals_votes_intraday.json', {}) or {}
    if old.get('generated_at') == out['generated_at'] and old.get('stocks') == out['stocks']:
        print('unchanged'); return
    write_json('signals_votes_intraday.json', out)
    print('written: %d stocks' % len(stocks))

if __name__ == '__main__':
    main()
