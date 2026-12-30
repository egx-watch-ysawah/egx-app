#!/usr/bin/env python3
"""annualised_eps_check.py [ROOT]

Reports-only reading: which cards carry an EPS base that is annualised, against the rule that a base is a real
twelve-month figure and never an annualisation.

WHY THIS EXISTS (main, 30 December 2026). Fifteen cards have been reported as an annualised-EPS lane for two days and
nobody could re-measure them, because the rule lives in card_templates.py - a program no workflow calls. So the lane was
not blocked by a refusal, it was a number with no instrument behind it. This is the instrument: it applies the same rule
to the card data and names the offenders. No writes, no generator, no freeze question.

THE RULE (card_templates.py and market_multiple_card.py): a base is a real twelve-month figure. Nine months times four
thirds and six months times two are calculations, not bases.

TWO SHAPES:
  annualised_base   - the card carries eps.main AND its basis says it was annualised
  annualised_no_main - the card records an annualised figure and carries no eps.main at all

Exit: always 0. This is a reading, not a gate; wiring it as a gate before the cards are fixed would make every build red
for a known population, which is the shape main refused.
"""
import glob
import json
import os
import re
import sys

MARKERS = re.compile(r'معدل سنوي|معدل سنوى|4\s*على\s*3|4/3|×\s*4|x\s*4|في\s*4\s*على\s*3|6\s*شهور.{0,60}(?:×|x)\s*2|(?:×|x)\s*2\b')


def cards(root):
    return sorted(glob.glob(os.path.join(root, 'studies_rest', 'studies_rest', 'pb', '*.json')))


def main(argv):
    root = argv[1] if len(argv) > 1 and not argv[1].startswith('--') else '.'
    a, b, clean = [], [], 0
    for f in cards(root):
        code = os.path.basename(f)[:-5]
        try:
            d = json.load(open(f, encoding='utf8'))
        except Exception:
            continue
        eps = d.get('eps')
        if isinstance(eps, dict):
            main_v = eps.get('main')
            basis = str(eps.get('basis') or '')
        else:
            main_v = eps if isinstance(eps, (int, float)) else None
            basis = ''
        has_marker = bool(MARKERS.search(basis))
        if isinstance(main_v, (int, float)) and has_marker:
            a.append((code, main_v, basis[:90]))
        elif main_v in (None, '') and has_marker:
            b.append((code, basis[:90]))
        else:
            clean += 1
    total = len(cards(root))
    # COUNT EACH CARD ONCE, AND SAY WHICH SHAPE WINS (main, 30 December 2026). A card that is annualised AND has no
    # eps.main is worse than either, but it must not be counted twice: it is counted under the shape that names what was
    # DONE - annualised base - and the overlap is printed beside the two totals so nobody adds them and gets a number
    # that is larger than the population. The clean count reconciles against the two shapes, not against their sum.
    overlap = [c for c, _, _ in a if c in {x for x, _ in b}]
    print('annualised eps: %d card(s) read, %d carry an annualised base, %d record one with no eps.main, overlap %d, '
          '%d clean' % (total, len(a), len(b), len(overlap), clean))
    print('  reconciliation: %d + %d + %d = %d of %d card(s)%s'
          % (len(a), len(b), clean, len(a) + len(b) + clean, total,
             '' if len(a) + len(b) + clean == total else ' - DOES NOT RECONCILE'))
    for code, v, basis in a:
        print('  annualised_base     %-6s eps.main %-10s %s' % (code, v, basis))
    for code, basis in b:
        print('  annualised_no_main  %-6s %s' % (code, basis))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
