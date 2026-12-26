#!/usr/bin/env python3
"""slim_regen.py: refresh fairvalue/ranges_slim.json from the pb cards, the ranges rows and the store.

The split is deliberate and it is the point of this file:
- the band fields (range, width_pct) come from fairvalue/ranges.json, the authority on whether a stock has a band;
- price and price_date come from store/<CODE>.json, the last confirmed close. The card's price is a session behind
  whenever close-build has not repriced since the last close, so a regen that takes the price from the card can only
  move it backwards (11 Dec 2026: 202 of 228 rows would have gone back one session);
- everything else is copied from the pb card.
Format kept: one line, ensure_ascii False, trailing newline.
Usage: python3 scripts/slim_regen.py <root>"""
import json, os, sys
root = sys.argv[1]; p = f'{root}/fairvalue/ranges_slim.json'; raw = open(p, encoding='utf8').read(); S = json.loads(raw)
R = json.load(open(f'{root}/fairvalue/ranges.json'))['rows']; n = 0
BAND = ('range', 'width_pct'); PRICE = ('price', 'price_date')
for code, s in S['rows'].items():
    d = json.load(open(f'{root}/studies_rest/studies_rest/pb/{code}.json', encoding='utf-8')); before = json.dumps(s, ensure_ascii=False, sort_keys=True)
    for k in ('price_provisional', 'direction_withheld', 'price_unconfirmed'):
        if k in R[code]: s[k] = R[code][k]
        elif k in ('price_unconfirmed', 'direction_withheld'): s.pop(k, None)   # a flag that lapsed on the ranges.json row must lapse in slim too (2 Dec 2026: KABO, SCTS stayed True)
    for k in list(s):
        if k in ('price_provisional', 'direction_withheld', 'price_unconfirmed'): continue
        elif k in BAND or k in PRICE: continue
        elif k in d and (k != 'as_of' or (d.get('status') in ('no_range', 'recorded_point') and d.get('as_of') == d.get('price_date'))): s[k] = d[k]
    # The card's own sentence about the price feed, carried into the slim so the list can say it. A card with no price
    # series prints it on its own page (BQDC, HALN, AJWA, AFDI, EGBE: «مفيش صفوف تداول للسهم ده في بياناتنا...»); the
    # list cannot read the card, and files_index.json answered the wrong question, so the fact has to travel here.
    if isinstance(d.get('feed_status_ar'), str) and d['feed_status_ar'].strip(): s['feed_status_ar'] = d['feed_status_ar']
    else: s.pop('feed_status_ar', None)
    rb = R[code].get('range')
    cb = d.get('range') if isinstance(d.get('range'), dict) else None
    # THE BAND COMES FROM THE CARD, WHICH IS WHAT THE READER SEES (main, 26 December 2026). It used to come from the
    # ranges.json row, on the assumption that the row and the card print the same band. They do not always: on 26 December
    # MASR's card carried 9.88 / 11.01 / 11.70 at 18.4% and the row and the slim carried 9.88 / 10.94 / 11.57 at 17.1%, so the
    # list and the card drew two different bands for one stock. The row is a generation behind whenever the writer has not
    # repriced since, and the card is the side the writer reproduces, so the slim follows the card and the row keeps its own
    # job: it says whether the stock has a band at all.
    if not R[code].get('withheld') and isinstance(rb, dict) and isinstance(rb.get('low'), (int, float)) and 'range' in s:
        if isinstance(cb, dict) and isinstance(cb.get('low'), (int, float)) and isinstance(cb.get('high'), (int, float)):
            s['range'] = dict(cb)   # the band the card prints, because that is the band the reader is looking at
            if 'width_pct' in s and isinstance(d.get('width_pct'), (int, float)): s['width_pct'] = d['width_pct']
        else:
            s['range'] = dict(rb)   # a card with no band of its own: the row's is the only one there is
            if 'width_pct' in s and R[code].get('width_pct') is not None: s['width_pct'] = R[code]['width_pct']
    # A band the row does not carry must not survive in the slim. The branch above only ever overwrites a band, so a
    # row whose band is withheld left the slim printing the old one: the header and the list drew a band the card and
    # the page had already dropped (BONY, 13 December 2026, withheld at 3x the market price). The empty
    # {low:null,base:null,high:null} shape that FIRE, PRCL and RAKT carry is left alone - it draws nothing.
    elif isinstance(s.get('range'), dict) and (s['range'].get('low') is not None or s['range'].get('high') is not None):
        s['range'] = None; s.pop('width_pct', None)
    sp = f'{root}/store/{code}.json'
    if os.path.exists(sp):
        bars = (json.load(open(sp, encoding='utf-8')).get('bars') or [])
        if bars:
            last = bars[-1]
            # THE STORE IS THE AUTHORITY FOR THE PRICE, AND THE CARD'S OWN SERIALISATION IS THE AUTHORITY FOR HOW IT IS
            # WRITTEN (24 December 2026). The store keeps a close as a float, the card writes a whole one as an int, and a
            # check that compares the two surfaces as serialised JSON read 12 identical prices as disagreements. A number
            # serialised two ways is a comparison that lies in both directions: it also reads a real difference as
            # agreement whenever the strings happen to match. So the integral case is written the way the card writes it.
            # When the card carries the same number, the slim takes the card's own representation, so the two surfaces
            # serialise one price one way; otherwise (a card a session behind) the store's value and the card's own rule
            # for a whole number stand.
            _num = lambda v: (d['price'] if isinstance(d.get('price'), (int, float)) and float(d['price']) == float(v)
                              else (int(v) if isinstance(v, (int, float)) and float(v) == int(v) else v))
            if isinstance(last, list) and len(last) >= 5:
                s['price'] = _num(last[4]); s['price_date'] = last[0]
            elif isinstance(last, dict) and last.get('close') is not None:
                s['price'] = _num(last['close']); s['price_date'] = last.get('date')
    # Status follows THIS row's band, not the card's. The row takes its band from ranges.json and its status from the
    # card, so a band the guard withdrew (13 December 2026, seven codes) left the card saying "range" beside a row with
    # range null: a page claiming a band it cannot print, and 4z comparing two identically-produced files would go green
    # over it. A row with no band cannot be "range". recorded_point claims no band either, so where the card records a
    # point the label stays (FIRE, PRCL, RAKT: restructuring, negative equity, liquidation) - it cannot contradict a row
    # that carries no band.
    rg = s.get('range') if isinstance(s.get('range'), dict) else {}
    L, H = rg.get('low'), rg.get('high')
    if isinstance(L, (int, float)) and isinstance(H, (int, float)):
        s['status'] = 'range'
    elif d.get('status') == 'recorded_point':
        s['status'] = 'recorded_point'
    else:
        s['status'] = 'no_range'
    # The band-derived fields follow the price THIS row carries, not the card's. The row takes its price from the store
    # and its other fields from the card, so a card repriced on 10 December next to a store closed on 14 December left a
    # 14 December price beside a 10 December percentage (AALR: price 207.99, above_range_pct 156.8, which is 222.64's
    # number). Same arithmetic as price_sync's own flag pass, deliberately: the slim and the card must not disagree
    # about what a percentage is measured from. No band, no marker and no percentage: a stale one copied from the card
    # (ELWA: below_range_pct -64.5, measured at 1.02 against a 2.87 low the row no longer carries) is cleared with it.
    P = s.get('price')
    if s['status'] == 'range' and isinstance(P, (int, float)):
        mk = 'above' if P > H else 'below' if P < L else 'inside'
        vals = {'price_marker': mk, 'above_range_flag': (mk == 'above'),
                'above_range_pct': round((P / H - 1) * 100, 1) if mk == 'above' else None,
                'below_range_pct': -round((1 - P / L) * 100, 1) if mk == 'below' else None}
        if mk != 'below': vals['below_range_flag'] = None
    else:
        vals = {'price_marker': None, 'above_range_flag': False, 'above_range_pct': None, 'below_range_pct': None, 'below_range_flag': None}
    for k, v in vals.items():
        if k in s: s[k] = v   # a key the row does not carry is not added: the file's shape stays what the reader reads
    n += before != json.dumps(s, ensure_ascii=False, sort_keys=True)
# THE FILE NAMES ITS OWN SESSION (main, 23 December 2026). A state file with no date of its own cannot be told from a
# stale one - the reader, the guard and the next engineer all have to infer it from the rows. The row keeps its own
# price_date where it has one; this is the file-level fact, the store session the file was written for.
# A tree without a store index cannot be stamped: the field is left as the file already carries it, because a session
# written from nothing is the same lie as a session written over stale rows.
try:
    _sess = (json.load(open(f'{root}/store/index.json', encoding='utf8')).get('as_of_max') or '')
except Exception:
    _sess = ''
if _sess: S['session'] = _sess
open(p, 'w', encoding='utf8').write(json.dumps(S, ensure_ascii=False) + '\n')
print('rows changed', n)
