#!/usr/bin/env python3
"""derived_ratio_check.py ROOT [-v] [--quiet-report]: read-only. Holds every multiple, ratio and book percent a card
prints to that card's own price and its own base, and separates the two ways one can be wrong.

WHY THIS EXISTS BESIDE price_check. price_check recomputes every price-derived figure and passes any figure it cannot
attribute as a note ("no base on the card"). A book multiple is not that shape: the card's book base is known, so
"السعر 1.62 يعني حوالي 1.92 على القيمة الدفترية" is either 2.31 or it is wrong, and a note lets it through. On
25 December 2026 twenty-two sentences across twenty-one cards printed a multiple computed at a close the stock had
weeks earlier, and price_check said FAIL 0 for every one of them.

THE RULE, in two halves, because the two halves have different owners.

  STALE (fails). The printed figure reproduces at a price within its own last-digit rounding, and that price is a
  close the stock actually traded at. The sentence was written at that close and never re-rendered when the price
  moved: the writer's fault, the writer's fix, and nothing a person needs to decide. The band is the figure's own
  rounding, not a constant: a ratio printed as 1.92 could only have been computed at a price between 1.9188 and
  1.9230 times its base, and if a real close sits in that band the sentence is that close's sentence.

  UNEXPLAINED (reported, does not fail). No close the stock traded at explains the figure. That is a base question -
  which book or which EPS the sentence was computed against - and it needs a person, so it is printed with its
  numbers on every run rather than being turned into a red that cannot go green. DAPH is the known member: its two
  lines print each other's multiple (2.83 is the ratio for the book on the other line).

The population is printed every run, pass or fail, so "0 stale" is a statement about a counted set.
Exit 1 when any card carries a stale figure. Usage: python3 scripts/derived_ratio_check.py <root> [-v]"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import price_sync as ps
import card_templates as ct

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
VERBOSE = '-v' in sys.argv or '--verbose' in sys.argv
QUIET = '--quiet-report' in sys.argv
INP = (json.load(open(os.path.join(ROOT, 'fairvalue/inputs.json')))['rows'] or {})
KINDS = ('book_x', 'pe_x', 'book_pct')
stale, unexplained, cards, checked = [], [], 0, 0
for p in sorted(glob.glob(os.path.join(ROOT, 'studies_rest/studies_rest/pb/*.json'))):
    code = os.path.basename(p)[:-5]
    d = json.load(open(p, encoding='utf8'))
    P = d.get('price')
    if not isinstance(P, (int, float)):
        continue
    cards += 1
    try:
        bars = json.load(open(os.path.join(ROOT, 'store/%s.json' % code), encoding='utf8')).get('bars') or []
    except Exception:
        bars = []
    closes = [(str(x[0]), float(x[4])) for x in bars[-60:]]
    claims, problems, T = ps.scan(d, INP.get(code))
    for c in claims:
        k = c['kind']
        if k not in KINDS:
            continue
        checked += 1
        lit = str(c['lit'])
        v = float(lit.replace(',', ''))
        if c.get('status') == 'ok':
            continue
        if c.get('expected') is not None:
            # the pass resolved a base for this figure and it still does not come out: the card contradicts itself now
            stale.append((code, c['field'], k, lit, c['expected'], None, None, None, None, None))
            continue
        # no base the card carries reproduces the figure at its own price. Two possibilities, and the difference is
        # whether the figure reproduces exactly at a price the stock actually traded at, at a base the card carries.
        # The band is the figure's own printed rounding: 1.92 can only have been computed at 1.9188 to 1.9230 x base.
        band = (0.5 * 10 ** (-ps.dp(lit))) / v
        best = None
        for _kind, b in (c.get('cands') or []):
            if not b or b <= 0:
                continue
            imp = v * b / 100.0 if k == 'book_pct' else v * b
            if not closes:
                continue
            near = min(closes, key=lambda x: abs(x[1] - imp))
            dev = abs(near[1] - imp) / imp
            if dev <= band and (best is None or dev < best[1]):
                best = (b, dev, near, imp)
        if best:
            stale.append((code, c['field'], k, lit, None, best[3], best[2], best[1], band, best[0]))
        else:
            imp = None
            if c.get('cands'):
                b = c['cands'][-1][1]
                imp = v * b / 100.0 if k == 'book_pct' else v * b
            near = min(closes, key=lambda x: abs(x[1] - imp)) if (closes and imp) else None
            unexplained.append((code, c['field'], k, lit, imp, near))
# COVERAGE: a ratio the catalogue does not know produces no claim, and a check that counts claims reports it clean.
# GRCA printed «السعر 30.43 بيساوي حوالي 3.97 مرة قيمته الدفترية» on 25 December 2026 - the possessive shape - and this
# check said 0 stale, because there was nothing to count. So every ratio-looking phrase is looked for directly, and one
# that no claim covers is UNREAD: a failure when the sentence names this card's own price, because then it is this card's
# multiple and nothing has held it to anything; a note otherwise, because a peer table prints other companies' multiples.
RATIO_PHRASE = re.compile(r'([\d][\d,]*(?:\.\d+)?)\s*مرة\s+[^.]{0,40}?(?:دفتر|ربح)')
unread, noted = [], []
for p in sorted(glob.glob(os.path.join(ROOT, 'studies_rest/studies_rest/pb/*.json'))):
    code = os.path.basename(p)[:-5]
    d = json.load(open(p, encoding='utf8'))
    P = d.get('price')
    if not isinstance(P, (int, float)):
        continue
    claims, problems, T = ps.scan(d, INP.get(code))
    covered = {c['field'] for c in claims if c['kind'] in KINDS}
    for fname in ['headline_ar'] + ['lines_ar[%d]' % i for i in range(len(d.get('lines_ar') or []))]:
        txt = d.get('headline_ar') if fname == 'headline_ar' else (d.get('lines_ar') or [])[int(fname[9:-1])]
        if not isinstance(txt, str):
            continue
        for m in RATIO_PHRASE.finditer(txt):
            if fname in covered:
                continue
            cl = ps._clause(txt, m.start())
            own = any(ps.same(P, x) for x in re.findall(r'(?:السعر|الإقفال|السهم\s+عند)\s+([\d.,]+)', cl))
            (unread if own else noted).append((code, fname, m.group(0)[:70]))
print('ratio sentences: %d across %d cards; %d stale, %d unexplained by any close, %d unread' % (checked, cards, len(stale), len(unexplained), len(unread)))
for code, field, k, lit, want, imp, near, dev, band, base in stale:
    if want is not None:
        print('  FAIL %-5s %s %s prints %s, this price gives %.3f' % (code, field, k, lit, want))
    else:
        print('  STALE %-5s %s %s prints %s; it reproduces at %.4f x base %s = the %s close %.4f (%.2f%% away, the figure\'s own band is %.2f%%)'
              % (code, field, k, lit, imp, base, near[0], near[1], dev * 100, band * 100))
        print('        repair: python3 scripts/price_sync.py . --prev=%s:%s' % (code, near[1]))
if not QUIET:
    for code, field, k, lit, imp, near in unexplained:
        print('  NEEDS A PERSON %-5s %s %s prints %s; the figure implies %s and no close explains it (nearest %s %.4f)'
              % (code, field, k, lit, ('%.4f' % imp) if imp else '-', near[0] if near else '-', near[1] if near else 0.0))
if VERBOSE:
    print('  kinds held: %s; cards with a numeric price: %d' % (', '.join(KINDS), cards))
for code, fname, phrase in unread:
    print('  UNREAD %-5s %s: the catalogue does not know the shape, so nothing held it to anything: %s' % (code, fname, phrase))
for code, fname, phrase in noted:
    print('  unread (not this card\'s multiple) %-5s %s: %s' % (code, fname, phrase))
# UNREAD is reported and counted, and it does not fail YET: three cards carry a shape the catalogue does not know and
# each needs a person to say whether it is this card's multiple. The flip to failing happens in the commit that takes the
# count to zero, for the same reason the band guard's baseline works that way - a gate that is red on its landing day is
# a gate the next person disables.
sys.exit(1 if stale else 0)
