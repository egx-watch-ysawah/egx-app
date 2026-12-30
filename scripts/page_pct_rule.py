#!/usr/bin/env python3
"""page_pct_rule.py ROOT [--check] [-v]

A percentage a page prints over a printed range is computed at build from the card's price and the range the sentence
itself prints, so it cannot sit at a close the stock has left.

WHY IT EXISTS (main, 30 December 2026): HDBK printed «نطاق القيمة 39.8 إلى 62.8 جنيه للسهم، والسعر 97.02 فوق النطاق
كله بحوالي 55%» - the card's 97.02 over the printed top of 62.8 is 54.49%, so 54%, and the sentence said 55%. The
figure was written by the 27 December close build and drifted as the price moved under it. page_pct_check found it and
could not repair it: it is a check with no writer, which is the orphan pattern - a gate that can only report will
redden one page at a time, forever.

THE CHECK IS THE PROOF AND THE ARITHMETIC IS ITS OWN. The expected value here is computed by page_pct_check's helpers,
with its rounding (half up on the magnitude) and its exclusion (a parenthesised base sitting between the range and the
percentage means the percentage is not the range's). This writer only replaces the literal the check measures, so the
two cannot drift apart; test_page_pct_rule asserts that a sentence this rule rewrites leaves the check clean.

    python3 scripts/page_pct_rule.py .            # rewrite
    python3 scripts/page_pct_rule.py . --check    # report only
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from page_pct_check import SAL, PCT, NUM, RANGE, _num, _rhu
from price_only_sync import dump_like

PRICE = re.compile(SAL + r' (' + NUM + r')')
ANY = re.compile(PCT + r' (' + NUM + r')%')


def rewrite_text(s, price):
    """(new_text, [(printed, expected)]) for one string"""
    changes = []
    pm = PRICE.search(s)
    if not pm:
        return s, changes
    for m in ANY.finditer(s):
        rg = None
        for cand in RANGE.finditer(s[:m.start()]):
            rg = cand                      # the last range before the percentage
        if not rg:
            continue
        # A PARENTHESISED BASE BETWEEN THE RANGE AND THE PERCENTAGE MEANS IT IS NOT THIS RANGE'S PERCENTAGE. But a
        # range that is ITSELF in brackets closes with the only parenthesis between them - «فوق نطاق القيمة كله (39.8
        # إلى 62.8) بحوالي 55%», HDBK's status line - and that bracket is the range's own, not a base's.
        _between = s[rg.end():m.start()].strip()
        if ')' in _between and _between != ')':
            continue
        high = _num(rg.group(2))
        if high <= 0:
            continue
        exp = _rhu(100 * (price / high - 1))
        printed = _num(m.group(1))
        if _rhu(printed) == exp:
            continue
        changes.append((m.group(1), str(exp), m.start(1), m.end(1)))
    new = s
    for lit, want, a, b in sorted(changes, key=lambda c: -c[2]):
        new = new[:a] + want + new[b:]
    return new, [(c[0], c[1]) for c in changes]


def walk(o, price, path, changed):
    if isinstance(o, dict):
        return {k: walk(v, price, path + '.' + k, changed) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, price, path + '[%d]' % i, changed) for i, v in enumerate(o)]
    if isinstance(o, str) and '%' in o and 'نطاق' in o:   # «نطاق» as well as «النطاق»: HDBK's status line reads «فوق نطاق القيمة كله (39.8 إلى 62.8) بحوالي 55%» and the definite article alone skipped it
        new, ch = rewrite_text(o, price)
        for printed, want in ch:
            changed.append((path, printed, want))
        return new
    return o


def main():
    root = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '.'
    CHECK = '--check' in sys.argv
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    pages, figures, details = 0, 0, {}
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(p)[:-5]
        card = cards.get(code)
        price = _num(str(card.get('price'))) if card and card.get('price') is not None else None
        if not price:
            continue
        d = json.load(open(p))
        changed = []
        new = walk(d, price, '', changed)
        if changed:
            pages += 1
            figures += len(changed)
            details[code] = changed
            if not CHECK:
                raw = open(p, 'rb').read()
                open(p, 'wb').write(dump_like(new, raw, raw))
    print(json.dumps({'pages_changed': pages, 'figures_changed': figures}, ensure_ascii=False))
    for c, v in details.items():
        for path, printed, want in v:
            print('FIX %-5s %-28s %s%% -> %s%%' % (c, path.replace('.stocks.' + c, ''), printed, want))
    return 0


if __name__ == '__main__':
    sys.exit(main())
