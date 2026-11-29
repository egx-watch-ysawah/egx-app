#!/usr/bin/env python3
"""flow_shared.py - the accumulation flow signal (rules A/B/C, same as flow_signal.py) computed from the SHARED official bars (idx/CODE.json and data.json),
with no Starta request of its own. Writes flow_signal.json in the same shape as flow_signal.py (the UI reads the same fields) plus a `build` stamp.

Rules (copied unchanged from flow_signal.py):
  A: traded value (close*volume) > 2x median value of the previous 60 sessions
  B: close in the top third of the day range: (close-low)/(high-low) >= 2/3
  C: up-day volume share over the last 10 sessions > 60% AND close > SMA20
  dedup: a fire is kept only if no kept fire in the previous 5 sessions.
Differences from flow_signal.py, on purpose or by data:
  - history: the shared layer keeps the last 300 to 700 bars per stock (flow_signal.py: the full Starta history). A, B, C look back 60 sessions at most, so today's
    A/B/C are the same; the 5-session dedup chain starts later, so `fired`, `lastFire` and `sessionsSinceLastFire` can differ in rare cases.
  - official bars only: today's preliminary candle is never used (its volume is not final).
Env: FLOW_OUT (output path, default flow_signal.json), FLOW_AS_OF (ignore bars after this date, for tests), FAKE_NOW.
"""
import json, os, sys, datetime
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from live_common import bars_by_code, now_cairo

MIN_SESSIONS = 80
MIN_COVER = 0.9      # the session is complete when at least this share of the stocks has its bar (same idea as signals_gen.py)

def load_df(bars, as_of=None):
    df = pd.DataFrame([b[:6] for b in bars], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date').drop_duplicates('date').set_index('date')
    for c in ['open', 'high', 'low', 'close', 'volume']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df = df.dropna()
    df = df[(df.volume > 0) & (df.low <= df[['open', 'close']].min(axis=1)) & (df[['open', 'close']].max(axis=1) <= df.high) & (df.close > 0)]
    if as_of: df = df[df.index <= pd.Timestamp(as_of)]
    return df

def conds(df):
    v = df.close * df.volume
    med60 = v.shift(1).rolling(60).median()
    A = v > 2 * med60
    B = ((df.close - df.low) / (df.high - df.low).replace(0, np.nan)) >= (2 / 3 - 1e-9)
    up = df.close > df.close.shift(1)
    us = (df.volume * up).rolling(10).sum() / df.volume.rolling(10).sum()
    C = (us > 0.6) & (df.close > df.close.rolling(20).mean())
    return A, B, C, us, med60

def kept_signals(df):
    A, B, C, _, _ = conds(df)
    fire = (A & B & C).fillna(False)
    kept, last = [], -10
    for i in np.flatnonzero(fire.values):
        if i - last > 5:
            kept.append(i); last = i
    return kept

def stock_entry(df):
    A, B, C, us, med60 = conds(df); kept = kept_signals(df); n = len(df); val = df.close * df.volume
    return {'fired': bool(kept and kept[-1] == n - 1), 'rawFired': bool(A.iloc[-1] and B.iloc[-1] and C.iloc[-1]),
            'A_valueGt2xMed60': bool(A.iloc[-1]), 'B_closeTopThird': bool(B.iloc[-1]), 'C_upVolShareAndGtSma20': bool(C.iloc[-1]),
            'volXmed60': round(float(val.iloc[-1] / med60.iloc[-1]), 2) if pd.notna(med60.iloc[-1]) else None,
            'upShare10': round(float(us.iloc[-1]), 2) if pd.notna(us.iloc[-1]) else None,
            'close': round(float(df.close.iloc[-1]), 4), 'lastFire': str(df.index[kept[-1]].date()) if kept else None,
            'sessionsSinceLastFire': int(n - 1 - kept[-1]) if kept else None, 'date': str(df.index[-1].date())}

def main():
    out = os.environ.get('FLOW_OUT', 'flow_signal.json'); as_of = os.environ.get('FLOW_AS_OF')
    n = now_cairo(); allb = bars_by_code()
    dfs = {}
    for c, b in allb.items():
        try:
            d = load_df(b, as_of)
            if len(d) >= MIN_SESSIONS: dfs[c] = d
        except Exception:
            pass
    cnt = {}
    for d in dfs.values():
        for k in d.index: cnt[str(k.date())] = cnt.get(str(k.date()), 0) + 1
    days = sorted(cnt)
    if not days: raise SystemExit('no bars')
    session = None
    for i in range(len(days) - 1, -1, -1):       # latest session that at least 90% of the stocks have (same completeness idea as the signals generator)
        d = days[i]
        if cnt[d] >= 20 and (i == 0 or cnt[d] >= MIN_COVER * cnt[days[i - 1]]): session = d; break
    session = session or days[0]
    doc = {'asof': session, 'generated_at': n.isoformat(timespec='seconds'),
           'source': 'official daily bars of the shared price layer (idx/*.json and data.json), no separate Starta request', 'session': session,
           'rule': {'A': 'traded value > 2x median of previous 60 sessions', 'B': 'close in top third of day range',
                    'C': '10-session up-day volume share > 60% and close > SMA20', 'dedup': 'no re-fire within 5 sessions of a kept fire',
                    'ruleAr': ['قيمة التداول النهارده أعلى من 200% من متوسط آخر 60 جلسة (الوسيط)', 'الإقفال في الثلث الأعلى من مدى اليوم',
                               'أكتر من 60% من حجم آخر 10 جلسات في أيام صاعدة والسعر فوق متوسط 20 جلسة']},
           'stocks': {}, 'errors': {}, 'notCurrent': {}}
    for c, d in sorted(dfs.items()):
        d = d[d.index <= pd.Timestamp(session)]
        if len(d) < MIN_SESSIONS: doc['errors'][c] = 'only %d usable sessions' % len(d); continue
        if str(d.index[-1].date()) != session: doc['notCurrent'][c] = str(d.index[-1].date()); continue   # no bar for the session: not shown as fresh
        doc['stocks'][c] = stock_entry(d)
    doc['build'] = {'built_at_cairo': n.isoformat(timespec='seconds'), 'session': session, 'stocks': len(doc['stocks']), 'not_current': len(doc['notCurrent'])}
    tmp = out + '.tmp'
    json.dump(doc, open(tmp, 'w'), ensure_ascii=False, indent=1); os.replace(tmp, out)
    print('session', session, '| stocks', len(doc['stocks']), '| not current', len(doc['notCurrent']), '| errors', len(doc['errors']), '| firing', [c for c, v in doc['stocks'].items() if v['fired']])

if __name__ == '__main__':
    main()
