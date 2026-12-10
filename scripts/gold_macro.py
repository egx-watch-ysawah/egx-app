#!/usr/bin/env python3
"""Builds gold/macro.json: the gold tab's macro numbers, refreshed from free keyless sources.
- Fed target rate: FRED DFEDTARL / DFEDTARU (fredgraph CSV, no key)
- Real 10y yield: FRED DFII10
- Dollar index (broad): FRED DTWEXBGS
- Fed-meeting hike odds: derived from the CME 30-day fed funds futures contract OF THE MEETING MONTH
  (Yahoo explicit symbol, e.g. ZQZ26.CBT for December 2026; the front contract ZQ=F rolls early and was
  observed pointing at the NEXT month, so it must not be used) + FRED DFF effective rate,
  CME FedWatch-style month-blend formula. Clamped 0..100. Sanity: implied month rate must sit within
  [fed lower -0.25, fed upper +0.5], and the contract shortName month must match, else no odds are written.
- Short-term key levels: 20d high/low + week high/low from COMEX GC=F daily (Yahoo), same as scenario.
Fail-safe: any fetch/sanity failure exits non-zero WITHOUT touching the existing file.
WGC central-bank buying and bank targets stay hand-maintained in the page (per approved plan)."""
import calendar, csv, datetime, io, json, math, sys, time, urllib.request
from zoneinfo import ZoneInfo

CAIRO = ZoneInfo('Africa/Cairo')

def get(url, ua='Mozilla/5.0', tries=3):
    err = None
    for i in range(tries):
        try:
            rq = urllib.request.Request(url, headers={'User-Agent': ua})
            return urllib.request.urlopen(rq, timeout=20).read().decode()
        except Exception as e:
            err = e; time.sleep(3 * (i + 1))
    raise SystemExit('fetch failed: %s %s' % (url, err))

def fred(series):
    rows = list(csv.reader(io.StringIO(get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + series, ua='curl/8.5.0'))))
    data = {r[0]: float(r[1]) for r in rows[1:] if len(r) > 1 and r[1] not in ('', '.')}
    if not data: raise SystemExit('no rows: ' + series)
    d = max(data)
    return {'value': data[d], 'through': d}

def yahoo_last(sym):
    # Live quote from chart meta (the daily close series for ZQ=F has been observed frozen for weeks).
    now = int(time.time())
    y = json.loads(get('https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d' % (sym, now - 40 * 86400, now + 86400)))['chart']['result'][0]
    m = y['meta']
    price = m.get('regularMarketPrice'); ts = m.get('regularMarketTime')
    if not price or not ts: raise SystemExit('no live quote in meta: ' + sym)
    age_h = (now - int(ts)) / 3600
    if age_h > 96: raise SystemExit('live quote stale: %s %dh' % (sym, age_h))
    return float(price), datetime.datetime.utcfromtimestamp(int(ts)).date().isoformat(), str(m.get('shortName') or ''), str(m.get('symbol') or '')

def yahoo_ohlc(sym, days=60):
    now = int(time.time())
    y = json.loads(get('https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d' % (sym, now - days * 86400, now + 86400)))['chart']['result'][0]
    q = y['indicators']['quote'][0]
    out = {}
    for t, h, l in zip(y['timestamp'], q['high'], q['low']):
        if h and l: out[datetime.datetime.utcfromtimestamp(t).date().isoformat()] = (float(h), float(l))
    if len(out) < 10: raise SystemExit('too few ohlc rows: ' + sym)
    return out

# FOMC meeting dates (second day of each meeting), hand-maintained once a year from the official calendar
# https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (verified 30 Nov 2026).
# 2027 has no December meeting listed; 16-17 Nov 2027 is a Monetary Policy Strategy Meeting, not a regular one.
FOMC = ['2026-12-09', '2027-01-27', '2027-03-17', '2027-04-28', '2027-06-09', '2027-07-28', '2027-09-15', '2027-10-27']

# CME 30-day fed funds futures month codes, Jan..Dec.
MONTH_CODE = ['F', 'G', 'H', 'J', 'K', 'M', 'N', 'Q', 'U', 'V', 'X', 'Z']
# Yahoo shortName suffix: first 2 letters of the English month (verified live 30 Nov 2026: Fe, Ma, Ma, Ju, Ju, Au, Se, No, De).
# Mar=May=Ma and Jun=Jul=Ju are ambiguous in the suffix, so meta.symbol equality is the exact check and this is secondary.
MONTH_ABBR = ['Ja', 'Fe', 'Ma', 'Ap', 'Ma', 'Ju', 'Ju', 'Au', 'Se', 'Oc', 'No', 'De']

def last_business_day(y, m):
    d = datetime.date(y, m, calendar.monthrange(y, m)[1])
    while d.weekday() >= 5: d -= datetime.timedelta(days=1)
    return d

def main():
    today = datetime.date.today()
    fed_l = fred('DFEDTARL'); fed_u = fred('DFEDTARU'); ry = fred('DFII10'); dxy = fred('DTWEXBGS'); dff = fred('DFF')
    for name, x in [('DFEDTARL', fed_l), ('DFEDTARU', fed_u), ('DFII10', ry), ('DTWEXBGS', dxy), ('DFF', dff)]:
        age = (today - datetime.date.fromisoformat(x['through'])).days
        if age > 12: raise SystemExit('%s stale: %s' % (name, x['through']))
    if not (0 < fed_l['value'] <= fed_u['value'] < 15): raise SystemExit('fed rate insane')
    if not (0 <= ry['value'] < 10): raise SystemExit('real yield insane')
    if not (80 <= dxy['value'] <= 200): raise SystemExit('dollar index insane')

    # FedWatch-style derivation for the next meeting: explicit meeting-month contract.
    meeting = next((m for m in FOMC if m >= today.isoformat()), None)
    fw = None
    if meeting:
        md = datetime.date.fromisoformat(meeting)
        expiry = last_business_day(md.year, md.month)  # 30-day fed funds futures expire on the last business day of the contract month
        if md >= expiry: raise SystemExit('FOMC list error: meeting %s not before its contract expiry %s' % (meeting, expiry))
        if today >= expiry:
            print('fedwatch skipped: contract for the %s meeting expired %s' % (meeting, expiry))
        else:
            sym = 'ZQ%s%02d.CBT' % (MONTH_CODE[md.month - 1], md.year % 100)
            price, zd, short, msym = yahoo_last(sym)
            if msym.upper() != sym.upper():
                raise SystemExit('contract mismatch: asked %s, Yahoo served %s' % (sym, msym))
            if not short.endswith(MONTH_ABBR[md.month - 1]):
                raise SystemExit('contract month mismatch: %s shortName "%s"' % (sym, short))
            if not (90 <= price <= 100): raise SystemExit('ZQ price insane: %s' % price)
            implied = 100 - price
            lo_b, hi_b = fed_l['value'] - 0.25, fed_u['value'] + 0.5
            if not (lo_b <= implied <= hi_b):
                print('fedwatch skipped: implied month rate %.3f outside sanity bound %.2f..%.2f' % (implied, lo_b, hi_b))
            else:
                dim = calendar.monthrange(md.year, md.month)[1]
                r0 = dff['value']
                before = md.day - 1
                after = dim - before
                # month-blend: rpost = (days-in-month x implied-month-rate - before-days x effRate) / after-days; odds = (rpost - effRate) / 25bp.
                # e.g. 9 Dec 2026: (31 x 4.055 - 8 x 3.88) / 23 = 4.116 -> (4.116 - 3.88) / 0.25 = 94%.
                rpost = (dim * implied - before * r0) / after
                p = (rpost - r0) / 0.25 * 100
                p = max(0.0, min(100.0, p))
                fw = {'meeting': meeting, 'hikeProb': round(p), 'impliedMonthRate': round(implied, 3),
                      'effRate': r0, 'effThrough': dff['through'], 'contract': sym, 'contractPrice': price,
                      'contractThrough': zd, 'derived': True,
                      'method': 'month-blend: %dd before / %dd after the meeting, 25bp step' % (before, after)}

    # Key short-term levels from COMEX gold daily
    o = yahoo_ohlc('GC=F')
    ds = sorted(o)
    def hlo(n):
        win = [o[d] for d in ds[-n:]]
        return round(max(h for h, _ in win), 2), round(min(l for _, l in win), 2)
    hi20, lo20 = hlo(20); hi5, lo5 = hlo(5)
    if not (500 <= lo5 <= hi5 <= hi20 <= 10000 and 500 <= lo20 <= hi20): raise SystemExit('levels insane')

    # WHY THIS GUARD EXISTS (keep it, do not tidy it away): FRED publishes the new target band hours after the
    # FOMC statement, so a run inside that window reads yesterday's band. Without this, the 22:50 UTC run on a
    # decision day would rewrite fedRate back to the pre-decision band and drop lastDecision, and the card would
    # go on claiming a decision while showing the rate from before it. A scheduled writer silently restoring a
    # stale value is worse than a stale file, because afterwards nothing looks wrong.
    # So: the later 'through' wins, and a recorded decision is carried forward until FRED itself reaches it.
    try: prev = json.load(open('gold/macro.json'))
    except Exception: prev = None
    last_decision = prev.get('lastDecision') if isinstance(prev, dict) else None
    band = {'lower': fed_l['value'], 'upper': fed_u['value'], 'through': fed_u['through']}
    # A decision dated the same day as FRED's last observation must still win: on the decision day FRED reports the
    # old band with the decision date on it, so a strict '>' left fedRate on the pre-decision range while lastDecision
    # carried the new one, and the card printed 3.75-4.00 above a line that said 4.00-4.25 for the same date.
    if isinstance(last_decision, dict) and str(last_decision.get('date', '')) >= str(band['through']):
        band = {'lower': last_decision['lower'], 'upper': last_decision['upper'], 'through': last_decision['date']}

    cairo_now = datetime.datetime.now(CAIRO)
    doc = {
        'kind': 'gold-macro', 'builtAt': cairo_now.strftime('%Y-%m-%d %H:%M'), 'builtAtTs': int(cairo_now.timestamp() * 1000),
        'fedRate': band,
        'realYield': {'value': ry['value'], 'through': ry['through']},
        'dollarIndex': {'value': round(dxy['value'], 2), 'through': dxy['through']},
        'fedWatch': fw,
        'levels': {'hi20': hi20, 'lo20': lo20, 'hi5': hi5, 'lo5': lo5, 'through': ds[-1]},
        'sources': {
            'fedRate': 'https://fred.stlouisfed.org/series/DFEDTARU',
            'realYield': 'https://fred.stlouisfed.org/series/DFII10',
            'dollarIndex': 'https://fred.stlouisfed.org/series/DTWEXBGS',
            'fedWatch': 'CME 30-day fed funds futures, meeting-month contract (Yahoo) + FRED DFF',
            'levels': 'COMEX GC=F daily (Yahoo Finance)'}
    }
    if last_decision: doc['lastDecision'] = last_decision
    # Write only when content changed, so the bot does not commit on every run (builtAt/builtAtTs always change).
    try: old = json.load(open('gold/macro.json'))
    except Exception: old = None
    if old is not None and {k: v for k, v in old.items() if k not in ('builtAt', 'builtAtTs')} == {k: v for k, v in doc.items() if k not in ('builtAt', 'builtAtTs')}:
        print('macro: no change'); return
    with open('gold/macro.json', 'w') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print('macro ok: fed %s-%s (%s), ry %s (%s), dxy %s (%s), fw %s' % (
        fed_l['value'], fed_u['value'], fed_u['through'], ry['value'], ry['through'], doc['dollarIndex']['value'], dxy['through'],
        'none' if not fw else '%s%% hike %s via %s' % (fw['hikeProb'], fw['meeting'], fw['contract'])))

if __name__ == '__main__':
    main()
