#!/usr/bin/env python3
"""card_band_identity_check.py ROOT: does a card's own multiples reproduce its own range from its own base?

REPORTS ONLY, AND IT EXITS 0 WHATEVER IT FINDS (main, 26 December 2026). It is a measurement first: nobody has counted this
population, and a check that goes red on a population nobody has measured stops the build for a reason nobody can size.

WHY IT EXISTS. Every other check in the tree compares a card to something else. PP16c asks whether a ranges.json row's range
is its own base times its own band. PP4 asks whether the card's range is the row's base times the pilot's band. mult_drift
asks whether the card's band follows from the peer computation. None of them asks the question a reader can ask with the card
alone: do these three multiples, times this base, give these three range figures?

GRCA is the proof that it matters. Its card carries 0.98 / 2.56 / 3.47 and a range of 7.51 / 19.43 / 27.09, which needs
0.97 / 2.51 / 3.50 from the 7.74 the statement gives. The card argues with itself in the one field the 25 December patches
did not touch, and it survives every check in the tree: the pilot skips it ("card range is not base x printed band") and
nothing else looks.

HOW IT DECIDES. The card does not always store a base, so the base is taken from the card's own middle point - range.base /
multiples.base - and every point is then recomputed from that one base and required to reproduce the printed figure at the
card's own printed precision. If the middle point is the odd one out, that is what fails, and the report names the three
implied bases so a person can see which point disagrees.

NOT A BAND CARD: no range, no multiples, a single point, or a card the catalogue marks as hand-set. Those are counted apart
and are not a vote.
"""
import glob
import json
import os
import sys


def _dp(v):
    s = ('%.10f' % v).rstrip('0')
    return len(s.split('.')[1]) if '.' in s else 0


def check_card(card):
    """(status, detail): status is 'ok', 'not_a_band' or 'argues'."""
    mult = card.get('multiples') or {}
    rg = card.get('range') or {}
    mk = {'low': 'low', 'base': 'base' if 'base' in mult else 'median', 'high': 'high'}
    if not all(isinstance(mult.get(mk[w]), (int, float)) for w in ('low', 'base', 'high')):
        return 'not_a_band', 'no three multiples'
    if not all(isinstance(rg.get(w), (int, float)) for w in ('low', 'base', 'high')):
        return 'not_a_band', 'no three-point range'
    dp = max(_dp(rg[w]) for w in ('low', 'base', 'high'))
    if mult[mk['base']] == 0:
        return 'not_a_band', 'zero middle multiple'
    b = rg['base'] / mult[mk['base']]
    bad = []
    for w in ('low', 'base', 'high'):
        want = round(b * mult[mk[w]], dp)
        # ONE UNIT IN THE LAST PRINTED PLACE, NOT HALF OF ONE. The base is itself a rounded figure and the range is printed
        # at dp, so a single step of the last place can be rounding twice over; two steps cannot. Without this the check
        # reports 70 cards and most differ by one hundredth - ACTF 6.66 against 6.67 - which is the check counting its own
        # rounding rather than a card arguing with itself.
        if abs(want - rg[w]) > 1.0 * 10 ** -dp + 1e-9:
            bad.append('%s prints %s, base %s x %s gives %s' % (w, rg[w], round(b, 4), mult[mk[w]], want))
    if bad:
        implied = ', '.join('%s %.4f' % (w, rg[w] / mult[mk[w]]) for w in ('low', 'base', 'high') if mult[mk[w]])
        return 'argues', '; '.join(bad) + ' [implied base per point: %s]' % implied
    return 'ok', ''


def main(root):
    cards = sorted(glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pb', '*.json')))
    ok = []
    argues = []
    not_a_band = []
    for p in cards:
        code = os.path.basename(p)[:-5]
        try:
            card = json.load(open(p, encoding='utf-8'))
        except Exception:
            not_a_band.append((code, 'unreadable'))
            continue
        st, detail = check_card(card)
        if st == 'ok':
            ok.append(code)
        elif st == 'argues':
            argues.append((code, detail))
        else:
            not_a_band.append((code, detail))
    print('card band identity: %d cards, %d reproduce their own range, %d argue with themselves, %d not a band card'
          % (len(cards), len(ok), len(argues), len(not_a_band)))
    for code, detail in argues:
        print('  ARGUES %-6s %s' % (code, detail))
    if '-v' in sys.argv or '--verbose' in sys.argv:
        for code, why in not_a_band:
            print('  not a band card %-6s %s' % (code, why))
    # THE FLIP CONDITION, SAID IN ITS OWN OUTPUT (main, 26 December 2026). A reader who finds this line in a build log needs
    # to know what turns it on, or the next person flips it by feel. It flips in the same commit that takes the population to
    # zero, and not before: a check that stops a good deploy for a reason it cannot yet repair is the guard-weakening fault
    # wearing the other coat.
    # THE POPULATION IN THE CONDITION IS THIS RUN'S, NOT A MEASUREMENT FROM THE DAY IT WAS WRITTEN (main, 28 December 2026).
    # It printed «Measured 26 December 2026: 14 arguing» while the run above it counted 10, so the one sentence whose job is
    # to say when this gate flips carried a count that had already stopped being true. A rule describing itself with a stale
    # number is the same fault as a card describing itself with a stale multiple.
    print('FLIP CONDITION: reports only, exits 0 whatever it finds. It becomes blocks-publish in the same commit that takes')
    print('  the arguing population to zero, and not before. This run: %d arguing of %d cards (%s).'
          % (len(argues), len(cards), ' '.join(c for c, _ in argues) if argues else 'none - the flip is due'))
    print("  A tolerance finer than the data's own precision reports the check's own rounding: at half a step in the last")
    print('  printed place this reported 70 cards, and the difference was one hundredth on most of them.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else '.'))
