#!/usr/bin/env python3
"""range_width.py: the ONE computation of a card's band width, from the card's own range, at the precision the card prints.

WHY THIS FILE EXISTS (24 December 2026). The card's `width_pct` and `ranges.json`'s `width_pct` were computed twice in
`pilot_peer_reprice.py` - one rounded to one decimal, the other to two - and neither was recomputed when another writer
moved the range. So 23 cards carried a percentage their own range contradicted, and the loudest were AMII printing 254.8
where its own range gives 200.93, ADPC 146.8 against 129.27, ECAP 147.3 against 130.08, ADRI 146.7 against 130.3. Two
computations of one number is the defect; the outliers were only the ones loud enough to notice.

One function, one input, one rounding. Both surfaces read this. The precision is the printed one: every template prints
`{width:1}`, so a stored two-decimal form was a second rounding and not a second truth.
"""

DP = 1   # the card prints one decimal; see the module docstring


def width_pct(rng):
    """(high / low - 1) x 100, rounded to the printed precision. None when there is no range to measure."""
    try:
        lo, hi = float((rng or {}).get('low')), float((rng or {}).get('high'))
    except (TypeError, ValueError):
        return None
    if lo <= 0 or hi <= 0:
        return None
    return round((hi / lo - 1) * 100, DP)
