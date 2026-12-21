#!/usr/bin/env python3
"""Builds gold/macro.json: the gold tab's macro numbers, refreshed from free keyless sources.
- Fed target band + effective rate: the New York Fed's markets API (keyless), targetRateFrom/targetRateTo/percentRate
  on the EFFR entry. Moved off FRED's DFEDTARL/DFEDTARU/DFF on 21 Dec 2026: fred.stlouisfed.org sits behind an edge
  (Akamai) that refuses this client on any request that is not already cached there, which is what the HTTP 403s were.
  The band is the same band, from the desk that publishes it, with its own statement date (effectiveDate).
- Real 10y yield: the US Treasury's own daily real yield curve (keyless CSV), 10 YR column. Moved off FRED DFII10 on
  21 Dec 2026 for the same reason: that fetch returned 403 from a runner on the first manual run after the band
  moved (run #44). Checked on the same dates: Treasury 10 YR 2.81 on 16 Dec and 2.86 on 17 Dec are exactly the
  values FRED DFII10 carried, so the measure is the same constant-maturity 10-year real yield.
- Dollar index (broad): the Fed's own H.10 weekly release (keyless), BROAD row = the series FRED calls DTWEXBGS
  (checked 21 Dec 2026: H.10 BROAD 11 Dec 125.1602 = FRED DTWEXBGS 125.16 through 2026-12-11), with the release's own
  observation dates.
- Fed-meeting hike odds: derived from the CME 30-day fed funds futures contract OF THE MEETING MONTH
  (Yahoo explicit symbol, e.g. ZQZ26.CBT for December 2026; the front contract ZQ=F rolls early and was
  observed pointing at the NEXT month, so it must not be used) + FRED DFF effective rate,
  CME FedWatch-style month-blend formula. Clamped 0..100. Sanity: implied month rate must sit within
  [fed lower -0.25, fed upper +0.5], and the contract shortName month must match, else no odds are written.
- Short-term key levels: 20d high/low + week high/low from COMEX GC=F daily (Yahoo), same as scenario.
Fail-safe: any fetch/sanity failure exits non-zero WITHOUT touching the existing file.
WGC central-bank buying and bank targets stay hand-maintained in the page (per approved plan)."""
import calendar, csv, datetime, io, json, math, re, sys, time, urllib.request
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

def treasury_real10():
    """10-year constant-maturity real yield, keyless, from the US Treasury's daily real yield curve file.
    Same measure FRED carries as DFII10 (checked 21 Dec 2026: 2.81 on 16 Dec, 2.86 on 17 Dec on both), read from the
    publisher instead of a mirror that refuses this client. Early January the current year's file can be empty, so the
    previous year's file is the fallback rather than a failure."""
    for year in (datetime.date.today().year, datetime.date.today().year - 1):
        url = ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/%d/all'
               '?type=daily_treasury_real_yield_curve&field_tdr_date_value=%d&page&_format=csv' % (year, year))
        rows = list(csv.DictReader(io.StringIO(get(url, ua='curl/8.5.0'))))
        data = {}
        for r in rows:
            d, v = (r.get('Date') or '').strip(), (r.get('10 YR') or '').strip()
            if not d or not v: continue
            try: data[datetime.datetime.strptime(d, '%m/%d/%Y').date().isoformat()] = float(v)
            except ValueError: pass
        if data:
            d = max(data)
            return {'value': data[d], 'through': d}
    raise SystemExit('treasury: no real yield rows for this year or last')

def nyfed_band():
    """Target band in force + effective rate, keyless, from the New York Fed's markets API.
    One call gives all three: targetRateFrom/targetRateTo are the band, percentRate is the effective rate, and
    effectiveDate is the date the desk published them. No key, no sign-up, and it answers where FRED's edge does not."""
    j = json.loads(get('https://markets.newyorkfed.org/api/rates/unsecured/all/latest.json', ua='curl/8.5.0'))
    for r in (j.get('refRates') or []):
        if r.get('type') == 'EFFR':
            lo, hi, eff, d = r.get('targetRateFrom'), r.get('targetRateTo'), r.get('percentRate'), str(r.get('effectiveDate') or '')
            if lo is None or hi is None or eff is None or not re.match(r'^\d{4}-\d{2}-\d{2}$', d):
                raise SystemExit('nyfed: EFFR row without a band, a rate or a date: %r' % (r,))
            return ({'value': float(lo), 'through': d}, {'value': float(hi), 'through': d}, {'value': float(eff), 'through': d})
    raise SystemExit('nyfed: no EFFR row in the response')

MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

def h10_broad():
    """Nominal broad dollar index, keyless, from the Fed's H.10 weekly release.
    The page's one table is COUNTRY / CURRENCY then one column per business day; the BROAD row is the index FRED calls
    DTWEXBGS. The year comes from the page's own 'Release Date', and a column month later than the release month belongs
    to the previous year, so a release straddling New Year still dates its columns correctly."""
    html = get('https://www.federalreserve.gov/releases/h10/current/', ua='curl/8.5.0')
    rel = re.search(r'Release Date:\s*([A-Z][a-z]+)\s+(\d{1,2}),\s*(\d{4})', html)
    if not rel or rel.group(1)[:3] not in MONTHS:
        raise SystemExit('h10: no release date on the page')
    rel_m, rel_y = MONTHS.index(rel.group(1)[:3]) + 1, int(rel.group(3))
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S)
    dates, broad = None, None
    for r in rows:
        cells = [re.sub(r'<[^>]+>', '', c).replace('&nbsp;', ' ').strip() for c in re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>', r, re.S)]
        if not cells: continue
        if cells[0].upper() == 'COUNTRY':
            dates = cells[2:]
        elif 'BROAD' in cells[0].upper() and dates:
            broad = cells[2:]
    if not dates or not broad:
        raise SystemExit('h10: BROAD row or its date header not found')
    pairs = []
    for d, v in zip(dates, broad):
        m = re.match(r'^([A-Z][a-z]{2})\.?\s*(\d{1,2})$', d)
        if not m or m.group(1) not in MONTHS: continue
        mo, day = MONTHS.index(m.group(1)) + 1, int(m.group(2))
        year = rel_y - 1 if mo > rel_m else rel_y
        try: pairs.append((datetime.date(year, mo, day).isoformat(), float(v)))
        except ValueError: pass
    if not pairs:
        raise SystemExit('h10: no usable BROAD observations')
    d, v = max(pairs)
    return {'value': v, 'through': d}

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
    fed_l, fed_u, dff = nyfed_band()   # band in force + effective rate, one keyless call (see the note in the docstring)
    ry = treasury_real10(); dxy = h10_broad()
    for name, x in [('nyfed band', fed_l), ('nyfed band', fed_u), ('treasury real 10y', ry), ('H.10 broad', dxy), ('nyfed effr', dff)]:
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
            'fedRate': 'https://markets.newyorkfed.org/api/rates/unsecured/all/latest.json',
            'realYield': 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_real_yield_curve',
            'dollarIndex': 'https://www.federalreserve.gov/releases/h10/current/',
            'fedWatch': 'CME 30-day fed funds futures, meeting-month contract (Yahoo) + NY Fed effective rate',
            'levels': 'COMEX GC=F daily (Yahoo Finance)'},
        'sourceNames': {
            'fedRate': 'NY Fed markets API (targetRateFrom/targetRateTo)',
            'realYield': 'US Treasury real yield curve, 10 YR',
            'dollarIndex': 'Fed H.10, BROAD (JAN06=100)',
            'effRate': 'NY Fed markets API (EFFR)',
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
