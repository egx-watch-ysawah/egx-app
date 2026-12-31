#!/usr/bin/env python3
"""A second vendor's close for every session we published, compared with ours. Verification only.

The app has one price source - TradingView - because that was the decision on 30 November 2026. Starta was dropped
rather than lost, and its last bar, 26 November, was the last independent number the app ever held: not one comparison
in signals_live_ledger.json is independent, they are all "TradingView vs TradingView".

This script asks a second vendor the one question nobody could answer since: does anyone else's close agree with ours?
It reads store/<CODE>.json, takes the last N sessions, asks Yahoo Finance for the same dates, and records, per code and
session, one of:
  MATCH     both numbers present and equal to the cent
  DIFFER    both present and not equal; both numbers and the percentage gap are recorded
  REFUSED   the request was not served: an HTTP status (429, 403, 404 ...) or no response at all. The row carries the
            status it got. A refusal is not an absence of data and must never read as one.
  UNCHECKED the request WAS served and carried no bar for that session, or there is no symbol for the code - never read
            as agreement

REFUSED AND UNCHECKED ARE TWO EVENTS, NOT ONE WORD (main, 30 December 2026). They used to collapse into UNCHECKED, so a
blocked egress read as "the vendor has no bar for that date" and an absence read as a block, in the same word that looks
like a verdict. On 29 and 30 December pod10's box took HTTP 429 on every request and the check printed UNCHECKED where
MATCH should have been.

WHERE THIS RUNS IS LOAD-BEARING, AND MOVING IT DOES NOT FIX THAT (main, 30 December 2026). Yahoo refuses pod10's
egress with 429 and serves this box in 0.07s with the same URL and the same bare `User-Agent: Mozilla/5.0`; the
difference is the address the request comes from, not the request. So the result of this check depends on where it is
run, which is a weakness no move repairs - it only stops the block. Any second attempt from another egress is worth
having (two that agree are stronger than either alone), and a run whose rows are all REFUSED is not a clean run.

WHERE THIS RUNS, AND WHY THAT IS WRITTEN HERE (main, 31 December 2026). The run that produced the 31 December split -
MATCH 745, WITHIN_RANGE 191, DIFFER 4, REFUSED 29, UNCHECKED 35 - was the close-build.yml step, on GitHub's ubuntu runner:
an egress Yahoo serves. Not pod10's box, which still takes 429. The proof is not the step's name: a MATCH row cannot come
out of a refusal, the run did not stop on 429 or 403 (which it does), and the same twelve-code subset re-run from the
publisher's box on 31 December reproduced the identical classification - 4 DIFFER, 35 UNCHECKED - with HTTP 200 on every
request. So the 745 is a statement about our closes and not about a source we cannot reach. The weakness the move does not
repair stands, and this paragraph is where it lives: a run from a refused egress must be read as blind, never as clean.

It never writes to the store, never feeds a page and never becomes a display source. Yahoo is a second vendor, not the
Egyptian Exchange: both ultimately take the exchange's print, so a systematic exchange-level error fools both. The
exchange's own end-of-day file is the better reference and is unreachable from here.

Throttling is a stop, not a retry: on 429, 403 or a challenge, the run ends and says COULD NOT RUN with the reason and
the codes it did not reach. A check that goes quiet when its source refuses is worse than no check.

    python3 scripts/close_second_source.py .                 # last 5 settled sessions, summary
    python3 scripts/close_second_source.py . --sessions 5 --json /tmp/second_source.json
    python3 scripts/close_second_source.py . --codes 20      # a first pass over twenty codes
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request

UA = 'Mozilla/5.0'
BASE = 'https://query1.finance.yahoo.com/v8/finance/chart/%s?range=1mo&interval=1d'
CENT = 0.005      # equal to the cent: both sides are printed to two decimals

# A CONSTANT FACTOR IS NOT A DISAGREEMENT, AND IT NEEDS ITS NUMBER AND ITS DATE ON THE ROW (main, 31 December 2026). ELEC
# reported DIFFER on four sessions in a row, 75.9 per cent apart each time: ours 1.55 / 1.62 / 1.58 / 1.56 against Yahoo
# 0.8812 / 0.9210 / 0.8982 / 0.8869. The ratio is exactly 1.000 through 20 December and exactly 1.759 from 21 December,
# which is not a wrong close but a restatement: Yahoo adjusted its own series 0.5685x at a corporate action on that
# ex-date and our store prints the unadjusted trade. Left as DIFFER it teaches a reader to ignore the DIFFER count, so a
# row whose ratio matches a recorded factor inside a session on or after its ex-date is ADJUSTED - recorded, never
# corrected, because both numbers are right in their own units. This is the RUBX treatment from 25 December.
# BOTH FACTORS ARE PROVISIONAL AND BOTH SIDES ARE RECORDED (main, 31 December 2026). ELEC's gap is seen as 0.5685 by
# Yahoo against our store and as 0.647 by our own live writer against the 1.5600 reference it holds, so neither number
# settles until the store's series is restated: quoting one of them would be quoting a side. RUBX is the same shape from
# the live side only, rejected today for -47.4 per cent against its 13.5500 reference (0.526), with no ex-date read yet.
ADJUSTED = {
    'ELEC': {'factor': 0.5685, 'ex_date': '2026-12-21', 'tolerance': 0.01, 'provisional': True,
             'sides': {'yahoo_vs_store': 0.5685, 'live_vs_reference': 0.647},
             'why': 'a corporate action restated the series; Yahoo adjusted 0.5685x on 2026-12-21 and our live writer '
                    'sees 0.647 against its own reference. Provisional: neither side settles until the store restates'},
    'RUBX': {'factor': 0.526, 'ex_date': None, 'tolerance': 0.01, 'provisional': True,
             'sides': {'live_vs_reference': 0.526},
             'why': 'the live writer rejects RUBX at -47.4 per cent against a 13.5500 reference, the constant-factor '
                    'shape recorded on 25 December. Provisional, and no ex-date read yet'},
}


def load_symbols(root):
    p = os.path.join(root, 'scripts/yahoo_symbols.json')
    try:
        return (json.load(open(p, encoding='utf-8')) or {}).get('symbols') or {}
    except Exception:
        return {}


def live_today(root):
    """The live file's rows and its held_back reasons, for telling OUR extend gap from the vendor's dead feed.

    A STORE THAT STOPS IS TWO DIFFERENT FAULTS (main, 31 December 2026). ELSH and MPRC carry a live row today while their
    stores stop on 17 and 10 December: their store was not extended, which is a build that skipped them. CFGH, EGSA and
    ELNA are held back by the writer as "stale_feed": their vendor series stopped printing. Calling both "stale_feed"
    would send the next reader to the vendor for a fault that is ours.
    """
    try:
        d = json.load(open(os.path.join(root, 'live_prices.json'), encoding='utf-8'))
        return set((d.get('prices') or {}).keys()), dict(d.get('held_back') or {})
    except Exception:
        return set(), {}


def store_bars(root, code):
    p = os.path.join(root, 'store/%s.json' % code)
    try:
        d = json.load(open(p, encoding='utf-8'))
    except Exception:
        return {}
    out = {}
    for b in d.get('bars') or []:
        try:
            out[str(b[0])[:10]] = float(b[4])
        except Exception:
            continue
    return out


def yahoo(sym, retries=0):
    req = urllib.request.Request(BASE % sym, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        status = r.status
        d = json.loads(r.read())
    res = (d.get('chart') or {}).get('result') or []
    if not res:
        return {}, status
    res = res[0]
    ts = res.get('timestamp') or []
    q = ((res.get('indicators') or {}).get('quote') or [{}])[0]
    out = {}
    for i, t in enumerate(ts):
        c = (q.get('close') or [None] * (i + 1))[i]
        if c is None:
            continue
        out[datetime.datetime.utcfromtimestamp(t).date().isoformat()] = {
            'close': float(c),
            'high': (q.get('high') or [None] * (i + 1))[i],
            'low': (q.get('low') or [None] * (i + 1))[i]}
    return out, status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root', nargs='?', default='.')
    ap.add_argument('--sessions', type=int, default=5)
    ap.add_argument('--codes', type=int, default=0)
    ap.add_argument('--only', default='', help='comma-separated codes to check, for looking at one case')
    ap.add_argument('--json', dest='out', default='')
    ap.add_argument('--pace', type=float, default=0.25)
    a = ap.parse_args()
    root = a.root
    today = datetime.datetime.now().date().isoformat()
    # THE UNIVERSE IS THE MANIFEST'S LIST, NOT THE DIRECTORY'S (28 December 2026). A directory listing is not a code
    # list: it carries store/index.json and store/manifest.json, which read as two stocks that never match, and it
    # silently drops a code the manifest still holds. The denominator has to be the universe the site publishes.
    codes = []
    try:
        _man = json.load(open(os.path.join(root, 'store/manifest.json'), encoding='utf-8'))
        codes = sorted({r['code'] for r in _man.get('rows') or [] if r.get('code')})
    except Exception:
        codes = []
    if not codes:
        codes = sorted(x[:-5] for x in os.listdir(os.path.join(root, 'store'))
                       if x.endswith('.json') and x[:-5].isalnum() and x[:-5] not in ('index', 'manifest'))
    if a.codes:
        codes = codes[:a.codes]
    if a.only:
        want = [c.strip().upper() for c in a.only.split(',') if c.strip()]
        codes = [c for c in want if c in set(codes)]
    # the last settled sessions: every date the store holds that is strictly before today
    dates = set()
    bars = {}
    for c in codes:
        bars[c] = store_bars(root, c)
        dates |= {d for d in bars[c] if d < today}
    sessions = sorted(dates)[-a.sessions:]
    syms = load_symbols(root)
    try:
        _sym = (json.load(open(os.path.join(root, 'scripts/yahoo_symbols.json'), encoding='utf-8')) or {})
        unmappable = _sym.get('unmappable') or {}
        vendor_notes = _sym.get('vendor_notes') or {}
    except Exception:
        unmappable = {}
        vendor_notes = {}
    report = {'generated_at': datetime.datetime.now().isoformat(timespec='seconds'), 'sessions': sessions,
              'source': 'Yahoo Finance chart API (second vendor, not the exchange)', 'codes': len(codes), 'rows': [],
              'state': 'ran'}
    no_store = {c for c in codes if not bars[c]}
    live_codes, held_back = live_today(root)
    for i, c in enumerate(codes):
        if c in no_store:
            report['rows'].append({'code': c, 'state': 'UNCHECKED', 'cause': 'no_store_file',
                                   'why': 'no store file for this code'})
            continue
        if c in unmappable:
            report['rows'].append({'code': c, 'symbol': None, 'state': 'UNCHECKED', 'cause': 'cannot_map',
                                   'why': 'unmappable: ' + unmappable[c]})
            continue
        sym = syms.get(c) or (c + '.CA')
        try:
            y, http = yahoo(sym)
        except urllib.error.HTTPError as e:
            # THE STATUS GOES ON THE ROW AND IN THE LOG, ONE LINE PER REQUEST (main, 30 December 2026). A block has to
            # read as a run of REFUSED rows with the code that caused it, not as a quiet absence of data.
            print('  HTTP %d %s (%s)' % (e.code, c, sym))
            report['rows'].append({'code': c, 'symbol': sym, 'state': 'REFUSED', 'status': e.code,
                                   'why': 'HTTP %d' % e.code})
            if e.code in (429, 403):
                report['state'] = 'could not run'
                report['reason'] = 'HTTP %d from Yahoo at %s after %d codes' % (e.code, c, i)
                break
            continue
        except Exception as e:
            # NOT SERVED, for a reason that has no status: a timeout, a dropped connection, a body that is not JSON.
            # Still a refusal to answer rather than an absence of a bar, so it is REFUSED with the reason named.
            print('  HTTP none %s (%s) %s' % (c, sym, type(e).__name__))
            report['rows'].append({'code': c, 'symbol': sym, 'state': 'REFUSED', 'status': None,
                                   'why': type(e).__name__})
            continue
        print('  HTTP %d %s (%s) %d bar(s)' % (http, c, sym, len(y)))
        for d in sessions:
            ours = bars[c].get(d)
            theirs = y.get(d)
            if ours is None or theirs is None:
                # EACH CAUSE IS NAMED, NOT COUNTED (main, 31 December 2026). One UNCHECKED number hid a population: on
                # 31 December it was 35 rows across twelve codes and none of them was the vendor failing to answer.
                # A reader cannot act on "35 unchecked". The causes are kept apart here - our extend gap, a dead vendor
                # feed, our store stopping for another reason, no store file at all, no vendor symbol, no vendor bar -
                # and the summary counts them, so the next run reports which of them moved.
                if ours is not None:
                    cause = 'vendor_no_bar'
                elif c in live_codes:
                    cause = 'store_not_extended'
                elif str(held_back.get(c) or '') == 'stale_feed':
                    cause = 'feed_stale'
                else:
                    cause = 'store_stops_before_session'
                report['rows'].append({'code': c, 'symbol': sym, 'date': d, 'state': 'UNCHECKED',
                                       'cause': cause,
                                       'why': 'no bar from ' + ('us' if ours is None else 'Yahoo')})
                continue
            yc = theirs['close']
            if abs(ours - yc) <= CENT:
                report['rows'].append({'code': c, 'symbol': sym, 'date': d, 'state': 'MATCH', 'close': ours, 'yahoo': yc})
                continue
            # TWO DEFINITIONS OF "CLOSE" ARE NOT A DISAGREEMENT (main, 28 December 2026). If our close sits inside the
            # range the vendor itself prints for that session, both agree the day traded between those two numbers and
            # differ only on which print is the close: the last trade, or the closing auction. That is a definition, and
            # it is recorded as one. Only a close outside the vendor's own high-low is a disagreement about the price.
            hi, lo = theirs.get('high'), theirs.get('low')
            row = {'code': c, 'symbol': sym, 'date': d, 'close': ours, 'yahoo': yc, 'diff_pct': round((ours / yc - 1) * 100, 2)}
            if hi is not None and lo is not None and lo - CENT <= ours <= hi + CENT:
                row['state'] = 'WITHIN_RANGE'
                row['at'] = 'high' if abs(ours - hi) <= CENT else ('low' if abs(ours - lo) <= CENT else 'inside')
                row['range'] = [lo, hi]
            else:
                adj = ADJUSTED.get(c)
                if adj and (adj['ex_date'] is None or d >= adj['ex_date']) and abs((ours / yc) * adj['factor'] - 1) <= adj['tolerance']:
                    row['state'] = 'ADJUSTED'
                    row['factor'] = adj['factor']
                    row['ex_date'] = adj['ex_date']
                    row['provisional'] = adj['provisional']
                    row['sides'] = adj['sides']
                    row['why'] = adj['why']
                else:
                    row['state'] = 'DIFFER'
                row['range'] = [lo, hi]
            report['rows'].append(row)
        time.sleep(a.pace)
    rows = report['rows']
    # A CHECK THAT CHECKED NOTHING MUST NOT REPORT AS RUN (main, 30 December 2026). 'state': 'ran' was set when the
    # report was built, before a single code was fetched, so a run in which every row ended UNCHECKED - no store file,
    # an unmappable symbol, a refused request, no bar from either side - printed "close second source: ran" and exited
    # 0. A green that checked nothing is the fault this repo keeps finding, and the fix is the count, not a new
    # opinion: what was actually compared decides the state. A run that stopped on 429/403 keeps the number it did
    # compare, so its reason and its count cannot disagree.
    compared = sum(1 for r in rows if r.get('state') in ('MATCH', 'WITHIN_RANGE', 'DIFFER'))
    report['compared'] = compared
    if report['state'] == 'ran' and compared == 0:
        report['state'] = 'nothing checked' if codes else 'no codes'
        report['reason'] = ('%d code(s) asked over %d session(s), %d row(s) written and not one of them compared: '
                            'every row is UNCHECKED, so nothing was checked against the vendor'
                            % (len(codes), len(sessions), len(rows)))
    elif report['state'] == 'could not run':
        report['reason'] = '%s; %d row(s) had been compared before it stopped' % (report.get('reason') or 'stopped', compared)
    for r in rows:
        if r.get('code') in vendor_notes:
            r['note'] = vendor_notes[r['code']]
    n = {s: sum(1 for r in rows if r['state'] == s) for s in ('MATCH', 'WITHIN_RANGE', 'DIFFER', 'ADJUSTED', 'REFUSED', 'UNCHECKED')}
    causes = {k: sum(1 for r in rows if r.get('cause') == k) for k in
              ('store_not_extended', 'feed_stale', 'store_stops_before_session', 'no_store_file', 'cannot_map', 'vendor_no_bar')}
    report['counts'] = dict(n, **{'cause_' + k: v for k, v in causes.items()})
    if n['REFUSED'] and compared == 0 and report['state'] == 'ran':
        # A run whose every attempt was refused did not check anything and did not find an absence either.
        report['state'] = 'could not run'
        report['reason'] = ('every request was refused (%d REFUSED row(s), first status %s), so nothing was compared '
                            'and nothing was found absent' % (n['REFUSED'], (rows[0].get('status') if rows else None)))
    print('close second source: %s (compared %d)' % (report['state'], compared))
    if report['state'] != 'ran':
        print('  reason: %s' % report.get('reason'))
    print('  sessions: %s' % ', '.join(sessions))
    print('  codes asked: %d, symbol map exceptions: %s' % (len(codes), ', '.join('%s->%s' % (k, v) for k, v in syms.items()) or 'none'))
    wr = [r for r in rows if r['state'] == 'WITHIN_RANGE']
    print('  MATCH %d, WITHIN_RANGE %d (a definition of the close: %d at the session high, %d at its low, %d between), DIFFER %d, ADJUSTED %d, REFUSED %d, UNCHECKED %d'
          % (n['MATCH'], n['WITHIN_RANGE'], sum(1 for wr_ in wr if wr_.get('at') == 'high'), sum(1 for wr_ in wr if wr_.get('at') == 'low'),
             sum(1 for wr_ in wr if wr_.get('at') == 'inside'), n['DIFFER'], n['ADJUSTED'], n['REFUSED'], n['UNCHECKED']))
    if n['UNCHECKED']:
        print('  UNCHECKED by cause: %d our store was not extended (a live row exists today), %d the vendor feed is '
              'stale, %d our store stops for another reason, %d no store file at all, %d cannot map to a vendor symbol, '
              '%d the vendor has no bar'
              % (causes['store_not_extended'], causes['feed_stale'], causes['store_stops_before_session'],
                 causes['no_store_file'], causes['cannot_map'], causes['vendor_no_bar']))
    for r in [x for x in rows if x['state'] == 'ADJUSTED'][:5]:
        print('  ADJUSTED %-6s %s  ours %s  yahoo %s  factor %s from %s' % (r['code'], r['date'], r['close'], r['yahoo'], r['factor'], r['ex_date']))
    if n['REFUSED']:
        print('  refused statuses: %s' % ', '.join('%s %s' % (r.get('code'), r.get('status')) for r in rows if r['state'] == 'REFUSED')[:200])
    for r in [x for x in rows if x['state'] == 'DIFFER'][:15]:
        print('  DIFFER %-6s %s  ours %s  yahoo %s  %s%%' % (r['code'], r['date'], r['close'], r['yahoo'], r['diff_pct']))
    for d in sessions:
        sr = [x for x in rows if x.get('date') == d]
        m = sum(1 for x in sr if x['state'] == 'MATCH')
        df = sum(1 for x in sr if x['state'] in ('DIFFER', 'WITHIN_RANGE', 'ADJUSTED'))
        un = sum(1 for x in sr if x['state'] == 'UNCHECKED')
        note = '  (the vendor has not published this session yet)' if un and m == 0 and df == 0 else ''
        print('  %s  MATCH %d  WITHIN_RANGE %d  UNCHECKED %d%s' % (d, m, df, un, note))
    for c in sorted({x['code'] for x in rows if x.get('note')}):
        print('  note %-6s %s' % (c, vendor_notes[c][:220]))
    unchecked = [x for x in rows if x['state'] == 'UNCHECKED']
    if unchecked:
        print('  UNCHECKED codes: %s' % ', '.join(sorted({x['code'] for x in unchecked}))[:300])
    if a.out:
        json.dump(report, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('  written: %s' % a.out)
    return 0 if report['state'] == 'ran' else 2


if __name__ == '__main__':
    sys.exit(main())
