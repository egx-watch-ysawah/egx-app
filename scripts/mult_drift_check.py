#!/usr/bin/env python3
"""mult_drift_check.py ROOT: does each card's band still follow from the multiples the peer computation produces?

ONE FIELD IS NOT THE CARD, AND ONE FILE IS NOT THE REFERENCE (26 December 2026). This check exists because the previous
one compared a card to ranges.json and reported 37 cards as wrong - and ranges.json's multiples turned out to reproduce
for ZERO of the 91 cards the peer computation can compute, while the cards' own multiples reproduced for 39. A check that
compares one file to another can only say they disagree; it cannot say which is right, and this morning it pointed 36
cards at the wrong one.

A CHECK'S MESSAGE IS PART OF ITS TEST (26 December 2026). The branch that refuses an unattributable number said "peer
multiple N in the text without its code", and its test never looked for a code: it asked whether the number could be
attributed to exactly one peer, and whether the sentence reads as a list of peer multiples. On NARE the number was the
row's own first quartile and the code printed beside it was another peer's, so the message sent a careful person to fix
eighteen sentences that were fine - and the eighteen were three different faults, none of them the one it named. A message
that states an absence must look for that absence; a message that states a comparison must name the two things compared.
The next person reads it under time pressure, at the moment they are deciding whether to edit a card, and a wrong message
is worse than a terse one.

So this asks the computation, not a file. It runs scripts/pilot_peer_reprice.py in survey mode (which writes nothing) and
classifies every card into three outcomes, counted apart:

  CONSISTENT   the card's band is its own base x its own printed multiples, and those multiples are what the computation
               produces today. Nothing to do.
  BEHIND       the card is internally consistent, and the computation produces different multiples: the peers have moved
               since the card's multiple date. Routine - it is what a pilot run updates. The multiple date and the
               sessions since it are named, because "behind" without a date is not actionable.
  INCONSISTENT the card's band is NOT its own base x its own printed multiples. The card argues with itself, and no
               question about which file is right can fix that. This is the class that would have caught the 26 December
               band repair, which moved the band and left the multiples in the same sentence.

A card the computation cannot reach (no peers, withheld, not a peer-multiple card) is counted separately as UNCOMPUTED
and is not a vote on any of the three.

Exit 2 while any card is INCONSISTENT, exit 0 otherwise. It reports; it does not write.
Usage: python3 scripts/mult_drift_check.py <root> [-v]
"""
import json, os, subprocess, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
VERBOSE = '-v' in sys.argv
TOL = 0.0051          # half a piastre on a band component, the same rule as band_drift_check


def band(code, base, mult):
    return {'low': base * mult['low'], 'base': base * mult['base'], 'high': base * mult['high']}


def same(a, b):
    return all(abs(a[k] - b[k]) <= TOL for k in ('low', 'base', 'high'))


def main():
    # --dry, not --survey: the survey reports eligibility and stops before the per-card plan, and the plan is what carries
    # nb. --dry runs the whole computation and writes nothing.
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'pilot_peer_reprice.py'), ROOT, '--dry'],
                       capture_output=True, text=True, cwd=ROOT)
    if r.returncode != 0:
        print('mult_drift_check: the peer computation did not run:')
        print((r.stderr or r.stdout)[-1500:])
        return 2
    survey = json.loads(r.stdout)
    rows = json.load(open(os.path.join(ROOT, 'fairvalue', 'ranges.json'), encoding='utf8')).get('rows') or {}
    out = {'CONSISTENT': [], 'BEHIND': [], 'INCONSISTENT': [], 'UNCOMPUTED': []}
    for code, v in sorted(survey.items()):
        if not isinstance(v, dict) or 'after' not in v:
            out['UNCOMPUTED'].append((code, (v or {}).get('skipped') if isinstance(v, dict) else 'not in the run'))
            continue
        card = json.load(open(os.path.join(ROOT, 'studies_rest', 'studies_rest', 'pb', code + '.json'), encoding='utf8'))
        rng = card.get('range') or {}
        mu = card.get('multiples') or {}
        base = (rows.get(code) or {}).get('base')
        mid = mu.get('base', mu.get('median'))
        if not all(isinstance(x, (int, float)) for x in (rng.get('low'), rng.get('high'), base, mu.get('low'), mid, mu.get('high'))):
            out['UNCOMPUTED'].append((code, 'card carries no band or no multiples'))
            continue
        printed = band(code, base, {'low': mu['low'], 'base': mid, 'high': mu['high']})
        nb = v['after'].get('nb')
        if not same({'low': rng['low'], 'base': rng['base'], 'high': rng['high']}, printed):
            out['INCONSISTENT'].append((code, {'card_range': rng, 'base_x_printed_mult': {k: round(x, 4) for k, x in printed.items()}}))
        elif nb and not same({'low': mu['low'], 'base': mid, 'high': mu['high']}, nb):
            out['BEHIND'].append((code, {'mult_date': card.get('mult_date'), 'printed': {'low': mu['low'], 'base': mid, 'high': mu['high']}, 'computed': nb}))
        else:
            out['CONSISTENT'].append((code, None))
    print('multiples: %d consistent, %d behind the computation, %d inconsistent, %d uncomputed'
          % (len(out['CONSISTENT']), len(out['BEHIND']), len(out['INCONSISTENT']), len(out['UNCOMPUTED'])))
    # UNCOMPUTED IS NOT ONE THING (main, 26 December 2026): a hundred withheld cards are the pipeline working, sixty with
    # no peers is a data gap that would never surface while it is folded into a total. So the reasons are counted apart,
    # with the numbers in each reason masked so one template is one line.
    if out['UNCOMPUTED']:
        import collections, re
        why = collections.Counter()
        for code, reason in out['UNCOMPUTED']:
            why[re.sub(r'\d+', 'N', str(reason or 'no reason given'))[:70]] += 1
        print('  uncomputed, by reason:')
        for reason, n in why.most_common():
            print('    %3d  %s' % (n, reason))
    for code, d in out['INCONSISTENT']:
        print('  INCONSISTENT %-6s card range %s is not base x its printed multiples %s' % (code, d['card_range'], d['base_x_printed_mult']))
    for code, d in out['BEHIND']:
        print('  BEHIND %-6s multiple date %s: printed %s, computed %s' % (code, d['mult_date'], d['printed'], d['computed']))
    if VERBOSE:
        for code, why in out['UNCOMPUTED']:
            print('  uncomputed %-6s %s' % (code, why))
    return 2 if out['INCONSISTENT'] else 0


if __name__ == '__main__':
    sys.exit(main())
