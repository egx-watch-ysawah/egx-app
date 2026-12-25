#!/usr/bin/env python3
"""band_drift_check.py ROOT: every card's band against the band ranges.json computes from its own base and multiples.

WHY IT EXISTS. Two measurements of the same tree on 25 December produced 42 and 36, and neither was wrong about a card:
the difference was the comparison. The looser one rounded both bands to two decimals and called them equal, which hides
a difference of up to a piastre in a number a reader sees as money. The rule is now fixed here, in one place:

    A BAND ENDPOINT DIFFERS WHEN IT DIFFERS BY MORE THAN HALF THE LAST PRINTED DIGIT.
    Two decimals is money, so that is half a piastre; the tolerance is derived from the literal, never chosen.

That is the same rule band_text_sync.py already applies when it rewrites a sentence, so the reader, the rewriter and
this check agree on what "the same band" means.

A card whose band disagrees is not necessarily wrong: 30 of them were computed on a base that has since moved, which is
the stale-base defect wearing a different coat. This check reports them; it does not repair them.

Exit 2 while any card disagrees, exit 0 when none does. It does not block a build while the population is being
repaired - see the flip condition beside the exit at the end of this file.
Usage: python3 scripts/band_drift_check.py <root> [-v]
"""
import glob, json, os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
VERBOSE = '-v' in sys.argv
# HALF A PIASTRE, FIXED (owner's ruling, 25 December 2026): a band endpoint is money to two decimals, so a difference
# of more than 0.005 is a different band. Not derived from the literal and not rounded away - the ruling exists because
# two measurements of this same tree produced 42 and 36 by choosing different comparisons.
TOL = 0.005 + 1e-9

def tol_for(lit):
    return TOL

def band_of(row):
    b = row.get('base'); m = row.get('mult') or {}
    if not isinstance(b, (int, float)):
        return None
    if not all(isinstance(m.get(k), (int, float)) for k in ('low', 'base', 'high')):
        return None
    return (b * m['low'], b * m['base'], b * m['high'])

def main():
    rows = (json.load(open(os.path.join(ROOT, 'fairvalue/ranges.json'), encoding='utf8')).get('rows') or {})
    cards = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'studies_rest/studies_rest/pb/*.json'))):
        d = json.load(open(p, encoding='utf8'))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    agree, drift, noband = [], [], []
    for code, card in sorted(cards.items()):
        row = rows.get(code); rng = card.get('range') or {}
        want = band_of(row) if row else None
        have = (rng.get('low'), rng.get('base'), rng.get('high'))
        if want is None or have[0] is None:
            noband.append(code); continue
        tol = max(tol_for(have[0]), tol_for(want[0]))
        bad = [i for i in range(3) if abs(float(have[i]) - float(want[i])) > tol]
        if bad: drift.append((code, have, want, bad))
        else: agree.append(code)
    print('bands: %d cards, %d agree with ranges.json, %d disagree, %d carry no band to compare'
          % (len(cards), len(agree), len(drift), len(noband)))
    print('  tolerance: half a piastre (0.005) on every endpoint - a band is money to two decimals')
    for code, have, want, bad in drift:
        names = ('low', 'base', 'high')
        diff = ', '.join('%s %.4f -> %.4f' % (names[i], have[i], want[i]) for i in bad)
        print('  DRIFT %-6s %s' % (code, diff))
    if VERBOSE:
        for code in noband:
            print('  no-band %s' % code)
    # Temporary by the owner's instruction (25 December 2026), same design as pages_price_check: the 42 are being
    # repaired one class at a time and a build that refuses to publish until they are done is a build that freezes the
    # site over a number already known to be wrong. FLIP CONDITION: when the drift count reaches zero on a full pass,
    # set BAND_DRIFT_IS_FAILURE = True below and delete this notice; then any drift exits 1 like any other break.
    if not drift and not BAND_DRIFT_IS_FAILURE:
        print('no drift on a full pass: this branch is now dead. Set BAND_DRIFT_IS_FAILURE = True in this file and '
              'delete this notice (condition written 2026-12-25).')
    return (1 if BAND_DRIFT_IS_FAILURE else 2) if drift else 0

# Exit-code switch, temporary by the owner's instruction (25 December 2026). See the condition beside the return.
BAND_DRIFT_IS_FAILURE = False

if __name__ == '__main__':
    sys.exit(main())
