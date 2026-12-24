#!/usr/bin/env python3
"""test_if_condition_numbers.py: every number inside an {{if:...}} condition is an edge of its card, or accounted for.

Replaces the standing check that lived inside test_band_threshold_batch.py (deleted the same day), which was the only
place anywhere that validated condition numbers and did it against a hard-coded list of twenty cards and a map of nine
literals. This one reads every templated card.

Why it matters, in main's words on 24 December 2026: those numbers are thresholds a reader is told to act on. A number in
a condition that is not a current edge of the card is a sentence telling him to watch a level that may not exist any
more, which is worse than a wrong price - a wrong price looks wrong, and a threshold looks like advice.

A condition number is EXPLAINED when it is one of:
  edge      - exactly a value the card carries: its range, its multiples, its fairvalue/ranges.json row, its peer_stats;
  rounded   - an edge rounded to the number of decimals the condition is written with (0.23 against an edge of 0.230);
  derived   - an entry in if_condition_values.json that states the base and the ratio it was computed from, with a
              tolerance. The file must be able to say "derived: this base x this ratio" and not only "this literal":
              a literal-only file becomes a list of exceptions and stops meaning anything within a month.

A condition number is REPORTED, never failed, in one of three classes:
  dead-branch     a marker= condition on a card that carries NO band. marker can never be below or above a band the card
                  does not have, so the sentence can never print: it is a level from a band that no longer exists, waiting
                  to become wrong the day the card gets a band back.
  stale-threshold a marker= condition on a card that HAS a band, where the number matches no edge of it. The sentence
                  does print, and it tells the reader to watch a level the card's own band does not contain.
  undocumented    a condition with no marker= whose number is not an edge and has no entry in the values file (the
                  alternative-method thresholds: "if the price is above X, this other basis would say ...").

WHY THESE THREE ARE WARN AND NOT FAIL, decided by main on 24 December: the fix is card and template edits owned by
somebody else, and blocking the publish path on sentences that are mostly dead code would stop the app updating. A red
that cannot go green stops meaning broken. But a check nobody sees is no check, so every run prints all three classes
by name, with every code and number in them, and the count is in the last line. They are visible until they are gone.

The suite fails when it finds no conditions at all: a check that cannot find its subject must fail loudly rather than
pass on nothing.

Run: python3 test_if_condition_numbers.py ROOT
"""
import json, os, re, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
COND = re.compile(r'\{\{if:([^}]*)\}\}')
NUM = re.compile(r'(?:gt|lt|near):(\d+(?:\.\d+)?)')
TEXT_KEYS = ('headline_ar', 'method_ar', 'confidence_ar', 'band_edge_ar', 'no_range_reason_ar', 'basis')
fails = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else ' :: ' + str(detail)))
    if not ok:
        fails.append(name)


def nums(o, out):
    if isinstance(o, dict):
        for v in o.values():
            nums(v, out)
    elif isinstance(o, list):
        for v in o:
            nums(v, out)
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        out.append(float(o))


tpl = J('fairvalue/card_templates.json')['rows']
rng = J('fairvalue/ranges.json')['rows']
vp = 'if_condition_values.json'
values = J(vp) if os.path.exists(os.path.join(root, vp)) else {'schema': 1, 'entries': {}}
entries = values.get('entries') or {}

dead, stale, undocumented = [], [], []
explained = {'edge': 0, 'rounded': 0, 'derived': 0}
cards_with_conditions = 0

for code in sorted(tpl):
    p = os.path.join(root, 'studies_rest/studies_rest/pb/%s.json' % code)
    if not os.path.exists(p):
        continue
    pb = json.load(open(p, encoding='utf8'))
    text = json.dumps({k: pb.get(k) for k in TEXT_KEYS}, ensure_ascii=False) + json.dumps(tpl[code], ensure_ascii=False)
    conds = COND.findall(text)
    if not conds:
        continue
    cards_with_conditions += 1
    rg = pb.get('range') if isinstance(pb.get('range'), dict) else {}
    band = [float(rg[k]) for k in ('low', 'base', 'high') if isinstance(rg.get(k), (int, float))]
    edges = []
    nums(pb.get('multiples') or {}, edges)
    nums(rng.get(code) or {}, edges)
    nums(pb.get('peer_stats') or {}, edges)
    edges += band
    for cond in conds:
        for n in NUM.findall(cond):
            v = float(n)
            ndp = len(n.split('.')[1]) if '.' in n else 0
            if any(abs(e - v) <= 1e-6 for e in edges):
                explained['edge'] += 1
                continue
            if any(abs(round(e, ndp) - v) <= 1e-9 for e in edges):
                explained['rounded'] += 1
                continue
            e = entries.get(code)
            hit = None
            if isinstance(e, dict):
                for item in (e.get('values') or []):
                    if isinstance(item, dict) and abs(float(item.get('value', 0)) - v) <= 1e-9:
                        hit = item
                        break
                for item in (e.get('derived') or []):
                    if not isinstance(item, dict):
                        continue
                    base = pb.get(item.get('base_field') or '') or (pb.get('multiples') or {}).get(item.get('base_field') or '')
                    if isinstance(base, (int, float)) and isinstance(item.get('ratio'), (int, float)):
                        want = float(base) * float(item['ratio'])
                        if abs(want - v) <= float(item.get('tolerance') or 1e-6):
                            hit = item
                            break
            if hit:
                explained['derived'] += 1
                continue
            row = (code, n, round(band[-1], 6) if band else None, cond[:40])
            if 'marker=' in cond:
                (stale if band else dead).append(row)
            else:
                undocumented.append(row)

check('the tree carries templated cards with {{if}} conditions (the suite has a subject)',
      cards_with_conditions > 0, cards_with_conditions)
check('every condition number is classified (edge, rounded, derived, or reported below)',
      explained['edge'] + explained['rounded'] + explained['derived'] + len(dead) + len(stale) + len(undocumented) > 0)
print('# explained: %d exact edge, %d edge rounded to the condition\'s decimals, %d documented as derived'
      % (explained['edge'], explained['rounded'], explained['derived']))

for label, rows in (('dead-branch', dead), ('stale-threshold', stale), ('undocumented', undocumented)):
    for code, n, edge, cond in rows:
        print('WARN %s %s %s :: nearest band edge %s :: %s' % (label, code, n, edge, cond))
    print('# %s: %d' % (label, len(rows)))

check('the explained classes are non-empty (the rule is doing work, not waving everything through)',
      explained['edge'] > 0)
print('# cards with conditions: %d | explained %d | dead-branch %d | stale-threshold %d | undocumented %d'
      % (cards_with_conditions, sum(explained.values()), len(dead), len(stale), len(undocumented)))

print('---')
print('FAILURES: %d' % len(fails))
sys.exit(1 if fails else 0)
