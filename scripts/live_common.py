"""Shared helpers for the intraday jobs (live_prices.py, prelim_sparks.py). Standard library only."""
import json, os, re, glob
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')
SESSION_OPEN, DATA_END = 10 * 60, 14 * 60 + 50   # the DATA window, same as inSessionNow() in feed.ts (Cairo minutes): the feed is 15
# minutes late, so it is still read to 14:50. This is not the session end: continuous trading stops at 14:15 and the day's price is
# fixed at 14:25 (feed.ts CONTINUOUS_END / CLOSE_SETTLED).
FINAL_AFTER = 15 * 60 + 5                              # after this the day is settled (close price is final)
HOLD_OLD_CLOSE = []  # same list as livepx.ts (empty since 3 Dec: the five stocks have two-source-confirmed bars through 2 Dec and update live like the rest)
SCAN_URL = 'https://scanner.tradingview.com/global/scan'  # the endpoint the app itself uses

def now_cairo():
    """FAKE_NOW (ISO, with offset) lets tests fake the clock."""
    f = os.environ.get('FAKE_NOW')
    return datetime.fromisoformat(f).astimezone(CAIRO) if f else datetime.now(CAIRO)

def phase(n, holidays):
    """'session' | 'after' | 'off'. Off on Fri/Sat, on holidays, and before the open."""
    if n.weekday() in (4, 5) or n.strftime('%Y-%m-%d') in holidays:
        return 'off'
    m = n.hour * 60 + n.minute
    if SESSION_OPEN <= m <= DATA_END:
        return 'session'
    return 'after' if m >= FINAL_AFTER else 'off'

def load_json(p, default=None):
    try:
        with open(p, encoding='utf8') as f:
            return json.load(f)
    except Exception:
        return default

def holidays():
    return set((load_json('egx_holidays.json', {}) or {}).get('dates', []))

def bars_by_code():
    """{CODE: [[date, o, h, l, c, v], ...]} from the shipped files: idx/CODE.json, store/CODE.json and data.json (the six portfolio stocks)."""
    out = {}
    for p in glob.glob('idx/*.json'):
        c = os.path.basename(p)[:-5]
        if not re.fullmatch(r'[A-Z0-9]+', c):
            continue
        b = (load_json(p, {}) or {}).get('bars')
        if isinstance(b, list) and b:
            out[c] = b
    for p in glob.glob('store/*.json'):   # the store holds the same history plus the TradingView closes after Starta's last day: merged by date, the store wins on a shared date
        c = os.path.basename(p)[:-5]
        if not re.fullmatch(r'[A-Z0-9]+', c):
            continue
        b = (load_json(p, {}) or {}).get('bars')
        if isinstance(b, list) and b:
            m = {str(x[0]): x for x in out.get(c, [])}
            m.update({str(x[0]): x for x in b})
            out[c] = [m[d] for d in sorted(m)]
    for c, s in ((load_json('data.json', {}) or {}).get('stocks') or {}).items():
        if isinstance(s, dict) and isinstance(s.get('bars'), list) and s['bars']:
            out.setdefault(c, s['bars'])
    return out

def history_before(bars, today):
    """Bars strictly before today's Cairo date (a nightly update may already have added today's bar)."""
    return [b for b in bars if str(b[0]) < today]

def guard(price, feed_prev, ref):
    """Same rules as guard() in ui2026/LivePrice.tsx. 'bad' = more than 20.5% from the reference close, the exchange's own daily
    band with a small margin rather than the 12% this carried: the app's own history has 1,248 days above 10.5% across 216 codes
    and only 11 codes that look like a genuine 10% limit (QA 10 Dec 2026), so a 12% guard rejected real sessions.
    'noPrev' = the feed's own previous close differs from ours by more than max(0.5%, 0.0015)."""
    if not ref:
        return 'ok'
    if abs(price / ref - 1) > 0.205:
        return 'bad'
    if feed_prev and feed_prev > 0 and abs(feed_prev - ref) > max(0.005 * ref, 0.0015):
        return 'noPrev'
    return 'ok'

def write_json(p, obj):
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write('\n')
    os.replace(tmp, p)
