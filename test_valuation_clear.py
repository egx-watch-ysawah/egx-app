#!/usr/bin/env python3
"""test_valuation_clear.py: the valuation_clear gate (default-closed inverse of the flagged split).

Covers QA's regression matrix:
  1. flagged + valuation_clear (HBCO, INEG): valuation gates open, series gates untouched.
  2. flagged-only (KWIN, SCFM): no valuation_clear; both gates closed.
  3. normal (ASCM): status normal, no valuation_clear.
  4. derivation: valuation_clear on the index matches card_status released exactly (sync in sync).
  5. client patches: the two valuation readers honor valuation_clear; the four series readers do not.
Run: python3 test_valuation_clear.py ROOT
"""
import json, os, re, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
src = lambda p: open(os.path.join(root, p), encoding='utf8').read()

idx = J('store/index.json')['rows']
cs = J('fairvalue/card_status.json')['rows']
fails = []

def check(name, ok):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok: fails.append(name)

# 1. HBCO / INEG: flagged + valuation_clear, series side untouched
for c in ('HBCO', 'INEG'):
    r = idx[c]
    check('%s index status still flagged (chart/indicators gate closed)' % c, r.get('status') == 'flagged')
    check('%s valuation_clear true' % c, r.get('valuation_clear') is True)
    check('%s indicators still null (flagged branch)' % c, r.get('indicators') is None)
    sf = J('store/%s.json' % c)
    check('%s store file status still flagged (storestock gate closed)' % c, sf.get('status') == 'flagged')
    check('%s card_status released' % c, cs[c].get('card_release') == 'released')

# 2. flagged-only codes: no valuation_clear
for c in ('KWIN', 'SCFM', 'NARE', 'NIPH'):
    check('%s flagged without valuation_clear' % c,
          idx[c].get('status') == 'flagged' and 'valuation_clear' not in idx[c])

# 3. a normal code
check('ASCM normal, no valuation_clear', idx['ASCM'].get('status') == 'normal' and 'valuation_clear' not in idx['ASCM'])

# 4. derivation matches card_status exactly
released = {c for c, r in cs.items() if r.get('card_release') == 'released' or r.get('status') == 'release'}
stamped = {c for c, r in idx.items() if r.get('valuation_clear') is True}
check('index valuation_clear set == card_status released set', stamped == released)

# 5. client source checks
cv = src('ui2026/ClosedValuation.tsx')
check('ClosedValuation opens on valuation_clear', "rw.valuation_clear!==true" in cv.replace(' ', ''))
mu = src('multiples.ts')
check('multiples guarded path honors valuation_clear', "rw0.valuation_clear!==true" in mu.replace(' ', ''))
check('multiples flaggedCard path honors valuation_clear', "sr0.valuation_clear !== true" in mu)
check('flaggedCard itself unchanged', re.search(r"export function flaggedCard\(d: any, sr: any\): any \{\n  if \(!d \|\| typeof d !== 'object' \|\| !sr \|\| sr.status !== 'flagged'", mu) is not None)
for p in ('storestock.ts', 'storehydrate.ts', 'scripts/store_index.mjs'):
    body = src(p)
    if p == 'scripts/store_index.mjs':
        check('store_index.mjs derives (writes) valuation_clear but its flagged branch is untouched',
              'csReleased' in body and '} else row.jumps = f.jumps;' in body)
    else:
        check('%s has no valuation_clear reader (series gate untouched)' % p, 'valuation_clear' not in body)

print('---')
print('FAILURES: %d' % len(fails))
sys.exit(1 if fails else 0)
