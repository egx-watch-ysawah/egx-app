#!/usr/bin/env python3
"""apply_shares_witnesses.py ROOT [--check]

Writes eps.shares_status into the pb cards from fairvalue/shares_witnesses.json. The reprice rewrites every card on each
close, so a sentence typed into a card by hand has a one-day life; the witness file is where it lives instead, and this
pass is what the writer runs so the sentence survives.

A witness also names the count it belongs to. If the card's eps.shares no longer matches it, that is printed and NOT
written over: the count is the writer's business and a silent overwrite would hide a reprice that moved a denominator.
A witness for a code with no card is loud, the same way apply_corrections treats a missing row.

--check reports without writing. Stdlib only."""
import json, os, sys

def apply(root, check=False):
    wp = os.path.join(root, 'fairvalue/shares_witnesses.json')
    if not os.path.exists(wp):
        return 0
    doc = json.load(open(wp, encoding='utf-8'))
    written, current, missing, mismatch = [], [], [], []
    for e in doc.get('witnesses') or []:
        code = str(e.get('code') or '').upper()
        f = os.path.join(root, 'studies_rest/studies_rest/pb/%s.json' % code)
        if not os.path.exists(f):
            missing.append(code); continue
        d = json.load(open(f, encoding='utf-8'))
        eps = d.get('eps')
        if not isinstance(eps, dict):
            missing.append(code + '(no eps)'); continue
        if e.get('shares') and eps.get('shares') != e['shares']:
            mismatch.append('%s card %s witness %s' % (code, eps.get('shares'), e['shares']))
        st = e.get('status_ar')
        if not st:
            continue
        if eps.get('shares_status') == st:
            current.append(code); continue
        eps['shares_status'] = st
        written.append(code)
        if not check:
            open(f, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2) + '\n')
    print('shares witnesses: %d written, %d already current, %d not found, %d count mismatch'
          % (len(written), len(current), len(missing), len(mismatch)))
    for x in written: print('  written %s' % x)
    for x in missing: print('  NOT FOUND %s - no card for this witness' % x)
    for x in mismatch: print('  COUNT MISMATCH %s' % x)
    if missing:
        return 1
    return 0

if __name__ == '__main__':
    root = next((a for a in sys.argv[1:] if not a.startswith('-')), '.')
    sys.exit(apply(root, check='--check' in sys.argv))
