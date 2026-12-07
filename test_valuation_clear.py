#!/usr/bin/env python3
"""test_valuation_clear.py: the valuation_clear gate (default-closed inverse of the flagged split).

Covers QA's regression matrix:
  1. flagged + valuation_clear (HBCO, INEG, and the nine released on 6 Dec 2026): valuation gates open, series gates untouched.
  2. flagged-only (KWIN, NARE, NIPH): no valuation_clear; both gates closed.
  3. normal (ASCM): status normal, no valuation_clear.
  4. derivation: valuation_clear on the index matches card_status released exactly (sync in sync).
  5. client patches: the two valuation readers honor valuation_clear; the four series readers do not.
Run: python3 test_valuation_clear.py ROOT
"""
import json, os, re, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
src = lambda p: open(os.path.join(root, p), encoding='utf8').read()

idx_all = J('store/index.json')
idx = idx_all['rows']
cs = J('fairvalue/card_status.json')['rows']
fails = []

def check(name, ok):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok: fails.append(name)

# 1. HBCO / INEG: flagged + valuation_clear, series side untouched
for c in ('HBCO', 'INEG', 'ARAB', 'DTPP', 'GRCA', 'GSSC', 'MAAL', 'PHGC', 'SCFM'):
    r = idx[c]
    check('%s index status still flagged (chart/indicators gate closed)' % c, r.get('status') == 'flagged')
    check('%s valuation_clear true' % c, r.get('valuation_clear') is True)
    check('%s indicators still null (flagged branch)' % c, r.get('indicators') is None)
    sf = J('store/%s.json' % c)
    check('%s store file status still flagged (storestock gate closed)' % c, sf.get('status') == 'flagged')
    check('%s card_status released' % c, cs[c].get('card_release') == 'released')

# 2. flagged-only codes: no valuation_clear
for c in ('KWIN', 'NARE', 'NIPH', 'OCPH'):
    check('%s flagged without valuation_clear' % c,
          idx[c].get('status') == 'flagged' and 'valuation_clear' not in idx[c])

# 3. a normal code
check('ASCM normal, no valuation_clear', idx['ASCM'].get('status') == 'normal' and 'valuation_clear' not in idx['ASCM'])

# 4. derivation matches card_status exactly
released = {c for c, r in cs.items() if r.get('card_release') == 'released' or r.get('status') == 'release'}
stamped = {c for c, r in idx.items() if r.get('valuation_clear') is True}
check('index valuation_clear set == card_status released set', stamped == released)

# 4b. OCPH: band withdrawn on 7 Dec 2026, series still flagged, card_status not released
check('OCPH card_status not released (withheld, band withdrawn)', 'OCPH' not in released and cs['OCPH'].get('status') == 'withhold' and cs['OCPH'].get('card_release') == 'withheld')
check('OCPH index still flagged with no valuation_clear', idx['OCPH'].get('status') == 'flagged' and 'valuation_clear' not in idx['OCPH'])

# 4c. the derivation script's serializer reproduces the committed file byte for byte,
#     trailing newline included; it used to refuse to run on its own output
raw = open(os.path.join(root, 'store/index.json'), 'rb').read()
nl = b'\n' if raw.endswith(b'\n') else b''
rt = json.dumps(idx_all, ensure_ascii=False, separators=(',', ':')).encode('utf8') + nl
check('store/index.json round-trips through the sync serializer', rt == raw)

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

# 6. Option A render path: DATA presence behind the gate (the last failure was a gate opening onto empty content)
cv2 = src('ui2026/ClosedValuation.tsx')
check('ClosedValuation has the valuation_clear render branch', 'if(vc&&pb)' in cv2)
check('vc branch fires only on flagged + valuation_clear', "rw.status==='flagged'&&rw.valuation_clear===true" in cv2)
for c in ('HBCO', 'INEG'):
    pb = J('studies_rest/studies_rest/pb/%s.json' % c)
    rg = pb.get('range') or {}
    check('%s pb exists with non-empty headline_ar' % c, isinstance(pb.get('headline_ar'), str) and bool(pb['headline_ar'].strip()))
    check('%s pb numeric low<base<high' % c, all(isinstance(rg.get(k), (int, float)) for k in ('low', 'base', 'high')) and rg['low'] < rg['base'] < rg['high'])
    check('%s pb price_date present' % c, bool(pb.get('price_date')))
    check('%s pb review_status PASS' % c, str(pb.get('review_status') or '').startswith('PASS'))
sl = J('fairvalue/ranges_slim.json')['rows']
check('HBCO slim price_unconfirmed true (marker shows)', sl['HBCO'].get('price_unconfirmed') is True)
check('HBCO slim direction_withheld true (direction line shows)', sl['HBCO'].get('direction_withheld') is True)
check('INEG slim clean (no marker)', sl['INEG'].get('price_unconfirmed') is not True and sl['INEG'].get('direction_withheld') is not True)
check('slim HBCO price_date == pb HBCO price_date (marker gate passes)', sl['HBCO'].get('price_date') == J('studies_rest/studies_rest/pb/HBCO.json').get('price_date'))
check('slim INEG price_date == pb INEG price_date', sl['INEG'].get('price_date') == J('studies_rest/studies_rest/pb/INEG.json').get('price_date'))

print('---')
print('FAILURES: %d' % len(fails))
sys.exit(1 if fails else 0)
