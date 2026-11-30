#!/usr/bin/env python3
"""Builds gold/macro.json: the gold tab's macro numbers, refreshed from free keyless sources.
- Fed target rate: FRED DFEDTARL / DFEDTARU (fredgraph CSV, no key)
- Real 10y yield: FRED DFII10
- Dollar index (broad): FRED DTWEXBGS
- Fed-meeting hike odds: derived from CME 30-day fed funds futures front contract (Yahoo ZQ=F)
  + FRED DFF effective rate, CME FedWatch-style month-blend formula. Clamped 0..100.
- Short-term key levels: 20d high/low + week high/low from COMEX GC=F daily (Yahoo), same as scenario.
Fail-safe: any fetch/sanity failure exits non-zero WITHOUT touching the existing file.
WGC central-bank buying and bank targets stay hand-maintained in the page (per approved plan)."""
import csv, datetime, io, json, math, sys, time, urllib.request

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
    return float(price), datetime.datetime.utcfromtimestamp(int(ts)).date().isoformat()

def yahoo_ohlc(sym, days=60):
    now = int(time.time())
    y = json.loads(get('https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d' % (sym, now - days * 86400, now + 86400)))['chart']['result'][0]
    q = y['indicators']['quote'][0]
    out = {}
    for t, h, l in zip(y['timestamp'], q['high'], q['low']):
        if h and l: out[datetime.datetime.utcfromtimestamp(t).date().isoformat()] = (float(h), float(l))
    if len(out) < 10: raise SystemExit('too few ohlc rows: ' + sym)
    return out

# FOMC meeting dates (second day of each meeting), hand-maintained once a year from federalreserve.gov.
# Review each December for the next year's calendar.
FOMC = ['2026-12-09', '2027-01-28', '2027-03-18', '2027-04-29', '2027-06-17', '2027-07-29', '2027-09-16', '2027-10-28', '2027-12-09']

def main():
    today = datetime.date.today()
    fed_l = fred('DFEDTARL'); fed_u = fred('DFEDTARU'); ry = fred('DFII10'); dxy = fred('DTWEXBGS'); dff = fred('DFF')
    for name, x in [('DFEDTARL', fed_l), ('DFEDTARU', fed_u), ('DFII10', ry), ('DTWEXBGS', dxy), ('DFF', dff)]:
        age = (today - datetime.date.fromisoformat(x['through'])).days
        if age > 12: raise SystemExit('%s stale: %s' % (name, x['through']))
    if not (0 < fed_l['value'] <= fed_u['value'] < 15): raise SystemExit('fed rate insane')
    if not (0 <= ry['value'] < 10): raise SystemExit('real yield insane')
    if not (80 <= dxy['value'] <= 200): raise SystemExit('dollar index insane')

    # FedWatch-style derivation for the next meeting
    meeting = next((m for m in FOMC if m >= today.isoformat()), None)
    fw = None
    if meeting:
        md = datetime.date.fromisoformat(meeting)
        days_out = (md - today).days
        price, zd = yahoo_last('ZQ=F')
        if not (90 <= price <= 100): raise SystemExit('ZQ price insane: %s' % price)
        # front contract = current calendar month (the meeting month while meeting is this month)
        dim = 31  # days in meeting month; recompute properly below
        import calendar
        dim = calendar.monthrange(md.year, md.month)[1]
        if days_out <= dim + 10:  # meeting inside the front-contract month
            implied = 100 - price
            r0 = dff['value']
            before = md.day - 1
            after = dim - before
            rpost = (dim * implied - before * r0) / after
            p = (rpost - r0) / 0.25 * 100
            p = max(0.0, min(100.0, p))
            fw = {'meeting': meeting, 'hikeProb': round(p), 'impliedMonthRate': round(implied, 3),
                  'effRate': r0, 'effThrough': dff['through'], 'contract': 'ZQ=F', 'contractPrice': price,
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

    cairo_now = datetime.datetime.utcnow() + datetime.timedelta(hours=2)
    doc = {
        'kind': 'gold-macro', 'builtAt': cairo_now.strftime('%Y-%m-%d %H:%M'),
        'fedRate': {'lower': fed_l['value'], 'upper': fed_u['value'], 'through': fed_u['through']},
        'realYield': {'value': ry['value'], 'through': ry['through']},
        'dollarIndex': {'value': round(dxy['value'], 2), 'through': dxy['through']},
        'fedWatch': fw,
        'levels': {'hi20': hi20, 'lo20': lo20, 'hi5': hi5, 'lo5': lo5, 'through': ds[-1]},
        'sources': {
            'fedRate': 'https://fred.stlouisfed.org/series/DFEDTARU',
            'realYield': 'https://fred.stlouisfed.org/series/DFII10',
            'dollarIndex': 'https://fred.stlouisfed.org/series/DTWEXBGS',
            'fedWatch': 'CME 30-day fed funds futures (Yahoo ZQ=F) + FRED DFF',
            'levels': 'COMEX GC=F daily (Yahoo Finance)'}
    }
    with open('gold/macro.json', 'w') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print('macro ok: fed %s-%s (%s), ry %s (%s), dxy %s (%s), fw %s' % (
        fed_l['value'], fed_u['value'], fed_u['through'], ry['value'], ry['through'], doc['dollarIndex']['value'], dxy['through'],
        'none' if not fw else '%s%% hike %s' % (fw['hikeProb'], fw['meeting'])))

if __name__ == '__main__':
    main()
