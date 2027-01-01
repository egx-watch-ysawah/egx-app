#!/usr/bin/env python3
"""band_sentence_report.py: name the labels that are neither the card's band nor a band of their own.

THE BLIND SPOT THIS EXISTS FOR (main, 1 January 2027). price_sync._foreign_range parses the band a sentence prints and compares
it with the card's L and H inside a 2% relative tolerance - about thirty-nine times the half-piastre rule band_drift_check uses
on a 9.81 band. scan() then uses that answer to SKIP rather than to report: `if foreign: break`. So a label stuck one digit off
is neither equal (inside the tolerance) nor foreign (outside it), takes the foreign branch, and nothing anywhere says so.

THE TWO RULES ARE THE SAME RULE AT DIFFERENT TOLERANCES, so this report does not parse anything: it imports _foreign_range and
calls it with a HALF-PIASTRE band substituted for the 2%, which is the only way the report and the skip branch cannot disagree
about what a sentence says. The 2% stays where the skip branch needs it.

THE THRESHOLD, with the band it was chosen against: a sentence's band is called FOREIGN when it differs from the card's by more
than max(0.005, 0.5% of the card's band width). On a 9.81 band that is five piastres of width, and a scenario band forty per
cent away is still foreign - it is nowhere near the line. The line exists for the case the 2% was hiding: a label one digit off,
which on a 9.81 band is a few piastres, not two per cent.

Output, one line per card in the space between: code, the sentence's band, the card's band, and the difference in piastres.
Exit 0 always - it is a report, and it becomes a gate once a week of runs names only stuck labels.

Usage: python3 scripts/band_sentence_report.py [--root .] [--limit N]
"""
import argparse
import json
import os
import re
import sys

HALF_PIASTRE = 0.005          # the equality rule band_drift_check already uses, in pounds
REL_FLOOR = 0.005             # half a per cent of the card's band width, as a floor for wide bands


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def card_bands(root):
    """code -> (L, H, the text a reader sees). The text is the headline plus the detail lines, which is what scan() reads."""
    out = {}
    for rel in ('studies_rest/studies_rest/pb',):
        d = os.path.join(root, rel)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.endswith('.json'):
                continue
            try:
                card = load(os.path.join(d, fn))
            except Exception:
                continue
            if not isinstance(card, dict):
                continue
            rg = card.get('range') or {}
            L, H = rg.get('low'), rg.get('high')
            if not isinstance(L, (int, float)) or not isinstance(H, (int, float)):
                continue
            text = '\n'.join([str(card.get('headline_ar') or '')] + [str(x) for x in (card.get('lines_ar') or [])])
            out[fn[:-5]] = (float(L), float(H), text)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default='.')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    sys.path.insert(0, os.path.join(a.root, 'scripts'))
    import price_sync

    cards = card_bands(a.root)
    in_space, precision, equal, foreign = [], [], 0, 0
    for code, (L, H, text) in sorted(cards.items()):
        if not text.strip():
            continue
        if price_sync._foreign_range(text, L, H):
            foreign += 1
            continue
        # The same parse, with the tolerance narrowed to the half-piastre rule: a band that is foreign at half a piastre but
        # equal at 2% is the population in the space between.
        narrow = _foreign_at(text, L, H, HALF_PIASTRE, REL_FLOOR)
        if narrow is None:
            equal += 1
            continue
        a_, b_ = narrow
        # PRINTED PRECISION IS NOT A STUCK LABEL (main, 1 January 2027): a sentence printed to one decimal against a card that
        # carries two differs by up to half of the last printed digit - five piastres - by construction, and counting that as
        # drift would make every such card look like a finding. Within five piastres on both ends is precision, and it is
        # counted on its own line so the drift count keeps meaning something.
        if abs(a_ - L) <= 0.05 and abs(b_ - H) <= 0.05:
            precision.append((code, a_, b_, L, H))
        else:
            in_space.append((code, a_, b_, L, H))
    print('band sentence report: %d cards carry a band, %d equal at the half-piastre rule, %d foreign at 2%%, '
          '%d printed-precision difference(s), %d IN THE SPACE BETWEEN'
          % (len(cards), equal, foreign, len(precision), len(in_space)))
    for code, a_, b_, L, H in precision:
        print('  PRECISION %-6s sentence %s-%s  card %s-%s  (within five piastres: printing, not drift)' % (code, a_, b_, L, H))
    for code, a_, b_, L, H in (in_space[:a.limit] if a.limit else in_space):
        print('  BETWEEN %-6s sentence %s-%s  card %s-%s  diff %.3f / %.3f' % (code, a_, b_, L, H, a_ - L, b_ - H))
    if not in_space:
        print('  (nothing in the space between: every band a sentence prints is either the card\'s own or a band of its own)')
    return 0


# A SENTENCE THAT NAMES ITSELF AS A SCENARIO IS A BAND OF ITS OWN, WHATEVER THE DISTANCE (main, 1 January 2027: a legitimate
# scenario band stays silent). MFSC's first hit proves the need: «حساسية: على أساس السنة المالية 2025/2026 لوحدها … النطاق يبقى
# 27.23 إلى 61.19» is a sensitivity computed on a different basis, not a label stuck a digit off - and it lands inside a
# half-piastre line only because that sensitivity happens to be close to the card's own band. Distance alone cannot tell the two
# apart; the word the sentence uses can.
SCENARIO = ('حساسية', 'سيناريو', 'لوحده', 'لوحدها', 'على أساس')


def bands_in(text):
    """Every band the text prints - price_sync's own parse, not a second one.

    THE SECOND SHAPE LIVES IN price_sync NOW (main, 1 January 2027): the parenthesised «جوه النطاق التقريبي (27.75 إلى 62.36)»
    that most cards print was invisible to _foreign_range, so the skip branch treated such a sentence as carrying no band at all.
    A report that can see a shape the skip branch cannot is the second opinion the reuse exists to prevent, so the shape went
    into the shared parse and both callers see it.
    """
    import price_sync
    return price_sync.bands_printed(text)


def _foreign_at(text, L, H, abs_tol, rel_floor):
    """The band a sentence prints, when it is not this card's band at the given tolerance. None when there is no band, or when
    the band is the card's own. This is price_sync's parse - the same regex, the same numbers - with a different tolerance."""
    tol = max(abs_tol, rel_floor * abs(H - L)) if H != L else abs_tol
    for a_, b_, pos in bands_in(text):
        if abs(a_ - L) <= tol and abs(b_ - H) <= tol:
            continue
        # the clause the band sits in, so a sensitivity is named as one and a stuck label is not excused by a word elsewhere
        clause = text[max(0, pos - 200):pos]
        if any(w in clause for w in SCENARIO):
            continue
        return (a_, b_)
    return None


if __name__ == '__main__':
    sys.exit(main())
