#!/usr/bin/env python3
"""band_guard_below.py ROOT [--check] [--only CODE,CODE]

A band whose low bound sits three times the market price is not shown.

The above side has had a guard since the review proposals: multiples.ts holds a card whose price is more than double
its high (px / high - 1 > 1) and the card prints why. The below side had none, and the measure that looks like it
covers it cannot: below_pct = (1 - close / low) x 100 is a fraction OF THE LOW, so it is bounded by 100 and a
threshold written as "more than 100" on it is dead code that reads like coverage. The mirror measure is unbounded:
low / price - 1.

The multiple is 3 because the app already enforces 3: ui2026/DecisionCard.tsx carries BELOW_RATIO_GUARD = 3, added on
11 December 2026, and has been hiding these bands on the card since. That number is the app's, not a decision anyone
took about this script, and a build that withheld at a different multiple would put the card and the app on different
rules again. It is deliberately later than the above side's 2x - the costs are not the same. Above, a band too far
under the price is a buy signal on a number the model may not support; below, a band too far over the price tells a
reader the stock is worth three times what the market pays, which is the number he would act on.

Measured on 13 December 2026, 185 rows carry a band and a price: 46 sit below the low at all, 28 past 1.25x, 20 past
1.5x, 13 past 1.75x, 10 past 2x, 8 past 2.5x, 7 past 3x. The seventh is NAHO, whose row carries no price at all and
whose card does, which is why the guard judges the card's price when the row has none.

Withholding happens on the row, the way BONY's was withheld on 13 December: the row loses its band with a reason, and
range_withdraw, slim_regen and page_dec_sync carry that through to the card, the slim and the page. Doing it on the
card alone would leave the slim - and so the header and the list - still drawing the band, and would leave the
closed-card path (ui2026/ClosedValuation.tsx, which prints the card's stored headline word for word) able to put the
band back in front of a reader after the screen had dropped it.

The row records which price the guard judged and where that price came from (guard_price, guard_price_source,
guard_price_date), because a row that is right for a reason nobody can reconstruct later is not evidence.

  python3 scripts/band_guard_below.py .              # report only, writes nothing
  python3 scripts/band_guard_below.py . --check      # same, explicit
  python3 scripts/band_guard_below.py . --write      # withhold every row past the guard
  python3 scripts/band_guard_below.py . --write --only AIDC   # the pilot: one row

Idempotent: a row that has no band is never touched.
"""
import json
import os
import sys

GUARD_RATIO = 3.0
REASON = 'band_far_below_price'
# The mirror, 20 December 2026: the same guard on the other bound. A band whose high sits a third of the
# market price is the same broken calculation seen from above, and the same sentence says so with the
# bound named - the low side's sentence says «الحد الأدنى» and printing that on an upper-side card would
# be false about which bound failed. Same shape, same vocabulary, no new number.
REASON_ABOVE = 'band_far_above_price'
NOTE_ABOVE = ('the band is arithmetic on its own inputs and it is withheld because its high bound sits at '
              'a %s of the market price (%s against %s)')
NOTE = ('the band is arithmetic on its own inputs and it is withheld because its low bound sits at %sx the market '
        'price (%s against %s): a reader would be told the stock is worth three times what the market pays, and at '
        'that distance the comparison describes the peer set rather than this stock')


def price_of(root, code, row):
    """The price the guard judges, with where it came from.

    Three sources, in order: the store's last close, the row's own price, then the card's price. The card is last
    because it is the number the screen compares against, and a row can carry a band with no price while its card
    carries both (NAHO: row price null, card price 0.124 against a low of 0.43). Without that fallback the row stays
    as it is and every surface that prints the row instead of the card keeps the band.
    """
    sp = os.path.join(root, 'store/%s.json' % code)
    if os.path.exists(sp):
        try:
            bars = (json.load(open(sp, encoding='utf-8')).get('bars') or [])
        except (ValueError, OSError):
            bars = []
        if bars and isinstance(bars[-1], list) and len(bars[-1]) >= 5:
            last = bars[-1][4]
            if isinstance(last, (int, float)) and last > 0:
                return last, 'store/%s.json last close' % code, bars[-1][0]
    p = row.get('price')
    if isinstance(p, (int, float)) and p > 0:
        return p, 'fairvalue/ranges.json row price', row.get('price_date')
    cp = os.path.join(root, 'studies_rest/studies_rest/pb/%s.json' % code)
    if os.path.exists(cp):
        try:
            c = json.load(open(cp, encoding='utf-8'))
        except (ValueError, OSError):
            c = {}
        cprice = c.get('price')
        if isinstance(cprice, (int, float)) and cprice > 0:
            return cprice, 'studies_rest/studies_rest/pb/%s.json price' % code, c.get('price_date')
    return None, None, None


def main(root, write=False, only=None):
    path = os.path.join(root, 'fairvalue/ranges.json')
    raw = open(path, encoding='utf-8').read()
    d = json.loads(raw)
    rows = d['rows']
    hit, kept = [], []
    for code, row in sorted(rows.items()):
        rg = (row or {}).get('range') or {}
        lo = rg.get('low')
        if not isinstance(lo, (int, float)):
            continue
        px, src, pdt = price_of(root, code, row)
        if not px or px <= 0:
            continue
        ratio = lo / px
        hi = rg.get('high')
        ratio_hi = (px / hi) if isinstance(hi, (int, float)) and hi > 0 else None
        side = None
        if ratio >= GUARD_RATIO:
            side = 'below'
        elif ratio_hi is not None and ratio_hi >= GUARD_RATIO:
            side = 'above'
        if side is None:
            if ratio > 1.5:
                kept.append((ratio, code))
            continue
        if only and code not in only:
            continue
        hit.append(((ratio if side == 'below' else ratio_hi), code, px, lo, hi, src, side))
        if write:
            row['stored_range'] = {'low': lo, 'base': rg.get('base'), 'high': hi}
            row['range'] = None
            row['computed'] = False
            row['band_kind'] = 'none'
            row['marker'] = None
            row['gap_pct'] = None
            if side == 'below':
                row['reason'] = REASON
                row['withheld_note'] = NOTE % ('%.2f' % ratio, ('%.2f' % lo).rstrip('0').rstrip('.'), ('%.2f' % px).rstrip('0').rstrip('.'))
            else:
                row['reason'] = REASON_ABOVE
                row['withheld_note'] = NOTE_ABOVE % ('%.2fx' % ratio_hi, ('%.2f' % px).rstrip('0').rstrip('.'), ('%.2f' % hi).rstrip('0').rstrip('.'))
            row['guard_price'] = px
            row['guard_price_source'] = src
            row['guard_price_date'] = pdt
            # the ground travels with the withdrawal (parent ruling 22 Dec 2026): a band that was computed and then held back is
            # not the same record as one that never existed, and the card already tells the reader which it is. This flag is the
            # field that says it, beside the price date and the stored_range the row keeps, so a withheld direction can name its ground.
            row['band_withdrawn'] = True
            row.pop('panel', None)
            row.pop('width_pct', None)
    if write and hit:
        open(path, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
    for ratio, code, px, lo, hi, src, side in sorted(hit, reverse=True):
        print('  %s %-6s %s %.2f  price %.2f (%s)  low %.2f  high %.2f' % ('WITHHELD' if write else 'WOULD WITHHOLD', code, ('low/price' if side == 'below' else 'price/high'), ratio, px, src, lo, hi))
    print(json.dumps({'guard_ratio': GUARD_RATIO, 'rows_past_guard': len(hit), 'written': bool(write and hit),
                      'largest_kept_ratio': round(max(kept)[0], 2) if kept else None}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    only = None
    for i, a in enumerate(sys.argv):
        if a == '--only' and i + 1 < len(sys.argv):
            only = [c.strip().upper() for c in sys.argv[i + 1].split(',') if c.strip()]
    sys.exit(main(root, write='--write' in sys.argv, only=only))
