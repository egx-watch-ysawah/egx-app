#!/usr/bin/env python3
"""width_check.py ROOT [--fix]: a card's width_pct must be the width of its own range, computed by the one function.

THE PUBLISH-PATH GATE for the defect found on 24 December 2026. 23 cards printed a band width their own range
contradicted - AMII 254.8 where its own range gives 200.93, ADPC 146.8 against 129.27, ECAP 147.3 against 130.08,
ADRI 146.7 against 130.3 - because the number was computed in two places with two roundings and neither was recomputed
when another writer moved the range. `range_width.py` is now the only computation; this reads the stored value back
against the range beside it, for every card and every ranges.json row, and exits 1 on any disagreement.

`--fix` rewrites the stored number from the range, editing only that value so the file's formatting is untouched.
The card and the range row are both measured, because two surfaces of one app disagreeing is what the suite caught and
no gate was watching.

Usage: python3 scripts/width_check.py . [--fix]
"""
import argparse, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from range_width import width_pct, DP

# EXACT: the stored value must BE the function's output, not merely close to it. A two-decimal form that rounds to
# the same one-decimal number is still a second rounding, and two roundings of one number is the defect.
TOL = 0.0
# The stored form is a float (repr), so `296` and `296.0` cannot differ as JSON text and be read as a disagreement by
# a check that compares serialised values: that is what left 22 fields looking different after the first rewrite.


def main(root, fix=False):
    bad, changed, files = [], [], 0
    cards = sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')))
    for p in cards:
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception as e:
            bad.append('%s: unreadable (%s)' % (os.path.basename(p), e)); continue
        want = width_pct(d.get('range'))
        have = d.get('width_pct')
        if want is None or have is None:
            continue   # no band to measure, or a card that deliberately carries no width
        if float(have) != want:
            bad.append('%s width_pct %s, its own range gives %s' % (d.get('code') or os.path.basename(p), have, want))
            if fix:
                raw = open(p, encoding='utf-8').read()
                new, n = re.subn(r'("width_pct":\s*)(-?[\d.]+)', lambda m: m.group(1) + repr(float(want)), raw, count=1)
                if n:
                    open(p, 'w', encoding='utf-8').write(new); changed.append(d.get('code')); files += 1
    rp = os.path.join(root, 'fairvalue/ranges.json')
    if os.path.exists(rp):
        raw = open(rp, encoding='utf-8').read(); R = json.loads(raw); rows = R.get('rows') or {}
        for code, row in rows.items():
            want = width_pct(row.get('range')); have = row.get('width_pct')
            if want is None or have is None:
                continue
            if float(have) != want:
                bad.append('ranges.json %s width_pct %s, its own range gives %s' % (code, have, want))
        if fix and bad:
            # one surgical rewrite of the rows that disagree, leaving every other byte alone
            for code, row in rows.items():
                want = width_pct(row.get('range')); have = row.get('width_pct')
                if want is None or have is None or float(have) == want:
                    continue
                pat = re.compile(r'("%s":\s*\{.*?"width_pct":\s*)(-?[\d.]+)' % re.escape(code), re.S)
                raw, n = pat.subn(lambda m: m.group(1) + repr(float(want)), raw, count=1)
                if n: changed.append(code + ' (ranges)')
            open(rp, 'w', encoding='utf-8').write(raw); files += 1
    if fix and files:
        print('fixed %d card(s) and the ranges rows that disagreed: %s' % (len(changed), ', '.join(changed[:30])))
    if bad:
        print('FAIL %d value(s) disagree with their own range' % len(bad))
        for b in bad[:30]: print('  ' + b)
        return 1
    print('width check: %d cards and %d ranges rows, every width_pct is its own range by the one function'
          % (len(cards), len(rows) if os.path.exists(rp) else 0))
    return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('root'); ap.add_argument('--fix', action='store_true')
    a = ap.parse_args(); sys.exit(main(os.path.abspath(a.root), a.fix))
