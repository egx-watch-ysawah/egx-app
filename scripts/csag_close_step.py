#!/usr/bin/env python3
"""csag_close_step.py ROOT SESSION: CSAG is a hold-type row (no computed range), so ranges_reprice/pb_reprice/slim_regen do not move its price.
This step moves it to the session's TradingView close (store/CSAG.json last bar): pb price/as_of/price_date/price_marker/above-below fields, headline, and the slim row.
Headline is always rewritten from the session close (reviewer rule 2 Dec 2026, relayed by the parent), never reused from yesterday. Band edges are read from the pb range, price has 2 decimals,
the weak-data sentence is in every variant. NEAR is NEAR_PCT of scripts/card_templates.py (the constant check_headlines.py uses), not a new one.
  at or inside the band, close/low - 1 <= NEAR : "داخل النطاق التقريبي (lo إلى hi)، قريب من أول النطاق"
  inside elsewhere                             : "جوه النطاق التقريبي (lo إلى hi)" + ", قريب من الوسط" (within NEAR of base) else ", تحت الوسط" (below base) else nothing
  below the low                                : "تحت النطاق التقريبي (lo إلى hi) بحوالي X%", X = 1 - close/low, one decimal half-up
  above the high                               : "فوق النطاق التقريبي (lo إلى hi) بحوالي X%", X = close/high - 1
A close exactly at lo or hi counts as inside. No bar for SESSION: nothing is written, ::warning:: printed, yesterday's price is never reused under a new date.
review_status: set to the reviewer's real PASS of this headline logic, 2 Dec 2026 16:56 EET (relayed by the parent), in pb and slim. Byte formats kept (pb in whatever style the file already carries, via dump_like, since pb_reprice rewrites it at indent 2 + NL; slim default separators + NL), round-trip checked. Idempotent."""
import json, sys, os, re
from price_only_sync import dump_like  # same helper pages_price_sync.py uses: keep the card in the JSON style it already has
from decimal import Decimal, ROUND_HALF_UP
root = sys.argv[1]; S = sys.argv[2]
STAMP = 'PASS (market reviewer 16:56)'   # real reviewer PASS on the CSAG step logic and wording, 2 Dec 2026 16:56 EET
def P(x): return os.path.join(root, x)
NEAR = float(re.search(r'^NEAR_PCT\s*=\s*([\d.]+)', open(P('scripts/card_templates.py'), encoding='utf8').read(), re.M).group(1))
bars = json.load(open(P('store/CSAG.json')))['bars']
if bars[-1][0] != S:
    print('::warning::CSAG has no bar for %s (last bar %s): nothing written' % (S, bars[-1][0])); sys.exit(0)
close = bars[-1][4]
pb = P('studies_rest/studies_rest/pb/CSAG.json'); raw = open(pb, 'rb').read(); d = json.loads(raw.decode('utf8')); d0 = json.loads(raw.decode('utf8'))
assert dump_like(d0, raw, d0) == raw, 'pb round-trip'   # same guard: the card must still round-trip in the style it is in; an unknown style still fails
lo, base, hi = d['range']['low'], d['range']['base'], d['range']['high']
def pct1(x): return Decimal(repr(round(x * 100, 6))).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)   # half-up, one decimal
band = '(%s إلى %s)' % (lo, hi); weak = 'النطاق ضعيف لأن معظم الربح مش من الإيرادات.'
above_flag, above_pct, below_pct = False, None, None
if close < lo:
    marker = 'below'; x = pct1(1 - close / lo); below_pct = round((close / lo - 1) * 100, 1)
    head = 'السعر %.2f تحت النطاق التقريبي %s بحوالي %s%%. %s' % (close, band, x, weak)
elif close > hi:
    marker = 'above'; x = pct1(close / hi - 1); above_flag = True; above_pct = round((close / hi - 1) * 100, 1)
    head = 'السعر %.2f فوق النطاق التقريبي %s بحوالي %s%%. %s' % (close, band, x, weak)
else:
    marker = 'inside'
    if (close / lo - 1) * 100 <= NEAR:
        head = 'السعر %.2f داخل النطاق التقريبي %s، قريب من أول النطاق. %s' % (close, band, weak)
    else:
        q = '، قريب من الوسط' if abs(close / base - 1) * 100 <= NEAR else ('، تحت الوسط' if close < base else '')
        head = 'السعر %.2f جوه النطاق التقريبي %s%s. %s' % (close, band, q, weak)
d['price'] = close; d['as_of'] = S; d['price_date'] = S; d['price_marker'] = marker
d['above_range_flag'] = above_flag; d['above_range_pct'] = above_pct; d['below_range_pct'] = below_pct
d['headline_ar'] = head; d['review_status'] = STAMP; d.pop('ex_dividend_price_approx', None)
open(pb, 'wb').write(dump_like(d, raw, d0))
sl = P('fairvalue/ranges_slim.json'); raw = open(sl, 'rb').read(); s = json.loads(raw.decode('utf8'))
assert (json.dumps(s, ensure_ascii=False) + '\n').encode('utf8') == raw, 'slim round-trip'
r = s['rows']['CSAG']; r['price'] = close; r['as_of'] = S; r['price_date'] = S; r['price_marker'] = marker
r['above_range_flag'] = above_flag; r['above_range_pct'] = above_pct; r['below_range_pct'] = below_pct; r['review_status'] = STAMP
open(sl, 'wb').write((json.dumps(s, ensure_ascii=False) + '\n').encode('utf8'))
print('CSAG %s: price %s, %s' % (S, close, head))
