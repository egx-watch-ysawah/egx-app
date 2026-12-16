#!/usr/bin/env python3
# one-off: rebased DGTZ on the independent 1 Dec 2026 close 2.00 (stockanalysis.com) over TradingView's preliminary 2.05. Run by hand and not wired to any workflow (marked 16 Dec 2026).
"""DGTZ release rebased on the independent 1 Dec 2026 close 2.00 (stockanalysis.com),
adopted over TradingView's preliminary 2.05 under the owner-approved rule (2 Dec 07:35:
a TV close contradicted by TV's own next-session open plus an independent close is overridden;
TV 2 Dec open = 2.00, stockanalysis 1 Dec close = 2.00).
Run from the repo root of a clean origin/main worktree. Edits only the DGTZ rows/fields below.
Every file is round-trip byte-checked before writing."""
import json, sys

def load_checked(path, dump):
    raw = open(path, 'rb').read()
    d = json.loads(raw.decode('utf8'))
    assert dump(d) == raw, path + ': round-trip mismatch, file not in expected byte format'
    return d, raw

def compact(d): return json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode('utf8')
def compact_nl(d): return compact(d) + b'\n'
def indent1(d): return json.dumps(d, ensure_ascii=False, indent=1).encode('utf8')
def indent1_nl(d): return indent1(d) + b'\n'
def indent2_nl(d): return json.dumps(d, ensure_ascii=False, indent=2).encode('utf8') + b'\n'
def slimfmt(d): return json.dumps(d, ensure_ascii=False).encode('utf8') + b'\n'  # default separators, as shipped

changed = []

# 1. store/DGTZ.json: 1 Dec bar close 2.05 -> 2.00 (O/H/L/V identical on both providers)
d, _ = load_checked('store/DGTZ.json', compact)
b = d['bars'][-1]
assert b[0] == '2026-12-01' and b[4] == 2.05 and b[1:4] == [2.09, 2.11, 1.99] and b[5] == 1122866, b
b[4] = 2.0
open('store/DGTZ.json', 'wb').write(compact(d)); changed.append('store/DGTZ.json')

# 2. store/index.json: close, chg (2dp vs prev 2.09), val (close*vol), spark last close
d, _ = load_checked('store/index.json', compact)
r = d['rows']['DGTZ']
assert r['close'] == 2.05 and r['prev_close'] == 2.09 and r['vol'] == 1122866 and r['spark']['c'][-1] == 2.05, r
r['close'] = 2.0
r['chg'] = round((2.0 / 2.09 - 1) * 100, 2)
assert r['chg'] == -4.31, r['chg']
r['val'] = round(2.0 * 1122866, 1)
assert r['val'] == 2245732.0, r['val']
r['spark']['c'][-1] = 2.0
open('store/index.json', 'wb').write(compact(d)); changed.append('store/index.json (price fields; valuation_clear via valuation_clear_sync.py after)')

# 3. fairvalue/ranges.json: flag resolved -> drop price_unconfirmed (mirrors released TYCN row shape)
d, _ = load_checked('fairvalue/ranges.json', compact_nl)
r = d['rows']['DGTZ']
assert r == {"code": "DGTZ", "computed": False, "reason": "no base", "price_date": "2026-11-30", "price_provisional": False, "price_unconfirmed": True}, r
del r['price_unconfirmed']
r['price_date'] = '2026-12-01'   # QA hold fix 1: the confirmed close date
d['counts']['price_unconfirmed'] = sum(1 for x in d['rows'].values() if x.get('price_unconfirmed') is True)
open('fairvalue/ranges.json', 'wb').write(compact_nl(d)); changed.append('fairvalue/ranges.json')

# 4. fairvalue/ranges_slim.json: price 2.00, drop price_unconfirmed (mirrors released TYCN slim row)
d, _ = load_checked('fairvalue/ranges_slim.json', slimfmt)
r = d['rows']['DGTZ']
assert r['price'] == 2.05 and r['price_unconfirmed'] is True and r['price_date'] == '2026-12-01', r
r['price'] = 2.0
del r['price_unconfirmed']
open('fairvalue/ranges_slim.json', 'wb').write(slimfmt(d)); changed.append('fairvalue/ranges_slim.json')

# 5. pb/DGTZ.json: recorded point 2.05 -> 2.00, same sentences, number only
d, _ = load_checked('studies_rest/studies_rest/pb/DGTZ.json', indent2_nl)
assert d['price'] == 2.05
assert d['headline_ar'].count('2.05') == 1 and d['no_range_reason_ar'].count('2.05') == 1
d['price'] = 2.0
d['headline_ar'] = d['headline_ar'].replace('2.05', '2.00')
d['no_range_reason_ar'] = d['no_range_reason_ar'].replace('2.05', '2.00')
old52 = 'بين 1.61 و 8.04 جنيه'; new52 = 'بين 1.61 و 6.45 جنيه (أدنى وأعلى سعر في الجلسات)'   # reviewer fix: 8.04 is outside 2 Dec 2025..1 Dec 2026; store bars give low 1.61 (27 Oct 2026) high 6.45 (25 Dec 2025), intraday
d['lines_ar'] = [x.replace(old52, new52) for x in d['lines_ar']]; d['no_range_reason_ar'] = d['no_range_reason_ar'].replace(old52, new52)
d['sources'].append({"label": "stockanalysis.com 1 Dec 2026 close", "url": "https://stockanalysis.com/quote/egx/DGTZ/history/", "date": "2026-12-01"})   # QA hold fix 2, QA's exact spec: added, not replacing the TradingView entry
d['review_status'] = 'PASS (market reviewer 14:03)'   # QA hold fix 2: refreshed review stamp
open('studies_rest/studies_rest/pb/DGTZ.json', 'wb').write(indent2_nl(d)); changed.append('studies_rest/studies_rest/pb/DGTZ.json')

# 6. fairvalue/market_multiple_cards.json: sentence + display close re-priced (same sentence, number only)
d, _ = load_checked('fairvalue/market_multiple_cards.json', indent1_nl)
c = (d.get('cards') or d.get('rows'))['DGTZ']
assert c['display']['close'] == 2.05 and c['sentence_ar'].count('2.05') == 1, c
c['sentence_ar'] = c['sentence_ar'].replace('2.05', '2.00')
c['display']['close'] = 2.0
open('fairvalue/market_multiple_cards.json', 'wb').write(indent1_nl(d)); changed.append('fairvalue/market_multiple_cards.json')

# 7. fairvalue/card_status.json: DGTZ row -> released, mirroring the applied TYCN row shape
d, _ = load_checked('fairvalue/card_status.json', indent1)
r = d['rows']['DGTZ']
t = d['rows']['TYCN']
assert r['status'] == 'withhold' and r['card_release'] == 'pending' and r['close'] == 2.09, r
assert t['status'] == 'release' and t['card_release'] == 'released', 'TYCN release not live in this tree'
r['status'] = 'release'
r['close'] = 2.0
r['close_date'] = '2026-12-01'
r['price_check'] = 'independent_match'
r['price_reason'] = ("stockanalysis.com (second provider) publishes the 30 Nov 2026 close 2.09, matching the store to the cent, "
                     "and the 1 Dec 2026 close 2.00 (same open/high/low/volume as the TradingView bar); TradingView's preliminary "
                     "1 Dec close 2.05 is contradicted by that print and by TradingView's own 2 Dec open 2.00, so the independent "
                     "2.00 is adopted under the owner-approved override rule (2 Dec 07:35) and the store close is rebased from 2.05 to 2.00")
r['close_check'] = 'two_provider'
r['provider_chain'] = t['provider_chain']
r['second_source'] = {"source": "stockanalysis.com/quote/egx/DGTZ/history/", "value": 2.0, "session": "2026-12-01",
                      "store_close_same_session": 2.0, "delta": 0.0, "matches_to_the_cent": True, "covers_latest_session": True}
r['card_release'] = 'released'
r['settles'] = None
# recount from rows, never hand-carried
rows = d['rows']
c = {
 'flagged': sum(1 for x in rows.values() if x.get('status') == 'withhold'),
 'release': sum(1 for x in rows.values() if x.get('status') == 'release'),
 'withhold': sum(1 for x in rows.values() if x.get('status') == 'withhold'),
 'card_pending': sum(1 for x in rows.values() if x.get('card_release') == 'pending'),
 'chart_blocked': sum(1 for x in rows.values() if x.get('chart_release') == 'blocked'),
 'valuation_hold': sum(1 for x in rows.values() if x.get('valuation_hold') == 'hold'),
}
assert c == {'flagged': 16, 'release': 4, 'withhold': 16, 'card_pending': 16, 'chart_blocked': 8, 'valuation_hold': 5}, c
d['counts'] = c
open('fairvalue/card_status.json', 'wb').write(indent1(d)); changed.append('fairvalue/card_status.json')

# 8/9. Re-pin the two gate tests that pinned DGTZ among the six unconfirmed codes (mutation proof = this diff)
def sub(path, pairs):
    s2 = open(path, encoding='utf8').read()
    for x, y in pairs:
        assert s2.count(x) == 1, (path, x[:60])
        s2 = s2.replace(x, y)
    open(path, 'w', encoding='utf8').write(s2)
    changed.append(path)

sub('test_v86_finalclose.mts', [
 ("const UNC = ['CRST', 'DGTZ', 'HBCO', 'IBCT', 'KABO', 'SCTS'];",
  "const UNC = ['CRST', 'HBCO', 'IBCT', 'KABO', 'SCTS']; // DGTZ released 2 Dec 2026: independent 1 Dec close 2.00 adopted over TradingView's preliminary 2.05 under the owner-approved source rule"),
 ("t('F3 price_unconfirmed is exactly the six (CRST HBCO KABO SCTS IBCT DGTZ), in ranges.json and slim',",
  "t('F3 price_unconfirmed is exactly the five (CRST HBCO IBCT KABO SCTS), in ranges.json and slim',"),
 ("R.counts.price_unconfirmed === 6)", "R.counts.price_unconfirmed === 5)"),
])
sub('test_v84_closedmatch.mts', [
 ("const U = ['CRST', 'HBCO', 'KABO', 'SCTS', 'IBCT', 'DGTZ'];",
  "const U = ['CRST', 'HBCO', 'KABO', 'SCTS', 'IBCT']; // DGTZ released 2 Dec 2026 (independent close 2.00, owner-approved source rule)"),
 ("t('C5 the six unconfirmed codes (move of 9.5% or more, or two readings) carry price_unconfirmed in slim',",
  "t('C5 the five unconfirmed codes (move of 9.5% or more, or two readings) carry price_unconfirmed in slim',"),
])

print('changed:', *changed, sep='\n  ')
