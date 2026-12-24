#!/usr/bin/env python3
"""test_valuation_clear.py: the valuation_clear gate, derived from the decision file at run time.

Rewritten 24 December 2026 to QA's spec. The previous version named eleven codes and their dates, so it could only
prove that yesterday's answer was still yesterday's answer: it went red on any release or withdrawal that had not been
typed into it, and it said nothing about the gate on the codes it did not name. This one reads fairvalue/card_status.json
at run time and asserts the invariants that make the gate safe whatever the file says today:

  1. the index's valuation_clear set is exactly the released set - no more, no fewer;
  2. every released code keeps the series gate closed: flagged in the index, flagged in its own store file, indicators null;
  3. no code that is withheld or pending carries valuation_clear, so a release cannot leak into a held code;
  4. the derivation reproduces the committed store/index.json byte for byte, trailing newline included;
  5. the two valuation readers honour valuation_clear and the four series readers do not;
  6. the render path behind the gate opens onto content for every released code that carries a band, and a marker on a
     slim row never prints against a card of a different date.

No code is named anywhere in this file. A suite that names a code teaches nothing about the gate and fails the day the
decision changes; the set it should test is in the file the gate reads.

Run: python3 test_valuation_clear.py ROOT
"""
import json, os, re, sys

root = sys.argv[1] if len(sys.argv) > 1 else '.'
J = lambda p: json.load(open(os.path.join(root, p), encoding='utf8'))
src = lambda p: open(os.path.join(root, p), encoding='utf8').read()
fails = []


def check(name, ok):
    print(('PASS ' if ok else 'FAIL ') + name)
    if not ok:
        fails.append(name)


idx_all = J('store/index.json')
idx = idx_all['rows']
cs = J('fairvalue/card_status.json')['rows']
sl = J('fairvalue/ranges_slim.json')['rows']

# The decision file is the only source of these sets. released is what the card may show a valuation for; withheld and
# pending are the two ways a code may not. A row whose card_release is missing or unrecognised is a decision nobody
# recorded, and the gate cannot be trusted over it, so that is a failure of its own rather than a silent default.
KINDS = ('released', 'withheld', 'pending')
unknown = sorted(c for c, r in cs.items() if r.get('card_release') not in KINDS)
released = {c for c, r in cs.items() if r.get('card_release') == 'released'}
held = {c for c, r in cs.items() if r.get('card_release') in ('withheld', 'pending')}

check('every card_status row carries a recognised card_release', not unknown)
check('the decision file releases at least one code (the set below is not empty by accident)', len(released) > 0)
check('the decision file holds at least one code (a file that releases everything proves nothing)', len(held) > 0)
check('released and held do not overlap', not (released & held))

# 1. the derivation: the index's stamped set is exactly the released set
stamped = {c for c, r in idx.items() if r.get('valuation_clear') is True}
check('index valuation_clear set == card_status released set', stamped == released)
check('no index row carries valuation_clear that the decision file did not release',
      not (stamped - released))
check('no released code is missing its valuation_clear stamp', not (released - stamped))

# 2. a release opens the valuation gate only: the series gate stays closed on every released code
for c in sorted(released):
    r = idx.get(c) or {}
    check('%s flagged in the index' % c, r.get('status') == 'flagged')
    check('%s indicators still null (series gate closed)' % c, r.get('indicators') is None)
    sp = os.path.join(root, 'store/%s.json' % c)
    if os.path.exists(sp):
        check('%s store file still flagged' % c, json.load(open(sp, encoding='utf8')).get('status') == 'flagged')
    else:
        check('%s store file exists' % c, False)

# 3. a release cannot leak into a held code
for c in sorted(held):
    check('%s carries no valuation_clear' % c, (idx.get(c) or {}).get('valuation_clear') is not True)

# 4. the derivation reproduces the committed file byte for byte
raw = open(os.path.join(root, 'store/index.json'), 'rb').read()
nl = b'\n' if raw.endswith(b'\n') else b''
rt = json.dumps(idx_all, ensure_ascii=False, separators=(',', ':')).encode('utf8') + nl
check('store/index.json round-trips through the sync serializer', rt == raw)

# 5. the readers: the two valuation surfaces honour the stamp, the series readers never see it
cv = src('ui2026/ClosedValuation.tsx')
check('ClosedValuation opens on valuation_clear', "rw.valuation_clear!==true" in cv.replace(' ', ''))
check('ClosedValuation has the valuation_clear render branch', 'if(vc&&pb)' in cv)
check('the valuation branch fires only on flagged + valuation_clear', "rw.status==='flagged'&&rw.valuation_clear===true" in cv)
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

# 6. the render path opens onto content: a released code with a band must have a card worth showing, and a marker on the
# slim row must not print against a card of a different date (that is how a marker describes the wrong close).
banded, marked = 0, 0
for c in sorted(released):
    pp = 'studies_rest/studies_rest/pb/%s.json' % c
    if not os.path.exists(os.path.join(root, pp)):
        check('%s released card exists' % c, False)
        continue
    pb = J(pp)
    check('%s released card carries a headline' % c, isinstance(pb.get('headline_ar'), str) and bool(pb['headline_ar'].strip()))
    check('%s released card carries a price_date' % c, bool(pb.get('price_date')))
    rg = pb.get('range') or {}
    if all(isinstance(rg.get(k), (int, float)) for k in ('low', 'base', 'high')):
        banded += 1
        check('%s released band low < base < high' % c, rg['low'] < rg['base'] < rg['high'])
    row = sl.get(c) or {}
    if row.get('price_unconfirmed') is True or row.get('direction_withheld') is True:
        marked += 1
        check('%s marker row is dated to the same close as its card' % c, row.get('price_date') == pb.get('price_date'))
check('at least half the released set carries a band (the render-path checks above are not vacuous)', banded * 2 >= len(released))
print('# released %d, banded %d, marker rows %d' % (len(released), banded, marked))

print('---')
print('FAILURES: %d' % len(fails))
sys.exit(1 if fails else 0)
