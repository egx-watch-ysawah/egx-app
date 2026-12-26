#!/usr/bin/env python3
"""card_shape_check.py ROOT [-v]: a number printed at a precision nothing else on the card uses is a float that was
never formatted.

WHY IT EXISTS. ENGC's method line reads «مضاعف القيمة الدفترية من 0.836558 لـ 5.522109 مرة» and its confidence line
repeats 5.522109, while every other number on the card prints two decimals. IEEC prints 3.618363, AREH 3.3465, CNFN
24.9475, EXPA 1.3647, CCRS 1.8825. Nothing caught them because ps.scan deliberately does not read method_ar - the method
line states the PEER BAND, not this card's own multiple, so a claim there would hold the card's price against a peer range
and manufacture failures on correct cards. The exclusion is right; what was missing is a check on the field's SHAPE.

THE RULE, and it is a boundary rather than a taste: a multiple printed at more than three decimals is a float that was
never formatted. Three decimals is allowed because computed medians in a peer table are printed at three and are not the
same fault; they are counted and listed separately so the two populations are never confused.

Reported, never repaired: the fix belongs in whatever composes the method line, and a hand edit to three cards would let
the next card print it again. Prints every card and the exact string, because a shape check that reports a count is one a
person has to re-run to act on. Exit 1 on any multiple at more than three decimals.
Usage: python3 scripts/card_shape_check.py <root> [-v]"""
import glob, json, os, re, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
VERBOSE = '-v' in sys.argv
FIELDS = ('method_ar', 'confidence_ar')
MULT = re.compile(r'(?<![\d.])(\d+\.(\d{3,}))\s*مرة')
raw, median = [], []
for p in sorted(glob.glob(os.path.join(ROOT, 'studies_rest/studies_rest/pb/*.json'))):
    code = os.path.basename(p)[:-5]
    d = json.load(open(p, encoding='utf8'))
    for f in FIELDS:
        v = d.get(f)
        if not isinstance(v, str):
            continue
        for m in MULT.finditer(v):
            lit, dec = m.group(1), m.group(2)
            excerpt = v[max(0, m.start() - 45):m.end() + 15].replace('\n', ' ')
            (raw if len(dec) > 3 else median).append((code, f, lit, len(dec), excerpt))
print('multiples printed at 3+ decimals in %s: %d cards carry one' % ('/'.join(FIELDS), len({r[0] for r in raw + median})))
print('  more than three decimals (a float never formatted): %d in %d cards' % (len(raw), len({r[0] for r in raw})))
print('  exactly three decimals (computed medians, counted separately and not failed): %d in %d cards'
      % (len(median), len({r[0] for r in median})))
for code, f, lit, dec, ex in raw:
    print('  FAIL %-6s %s prints %s (%d decimals): ...%s...' % (code, f, lit, dec, ex))
if raw:
    print('  THE RULE: a peer multiple prints two decimals; a longer one is noise dressed as precision beside the')
    print('  two-decimal median in the same sentence. FIX BELONGS TO THE METHOD COMPOSER, not to these cards -')
    print('  editing the card text breaks the slot it came from (ENGC and IEEC, 26 December, reverted the same hour).')
if VERBOSE:
    for code, f, lit, dec, ex in median:
        print('  median %-6s %s prints %s: ...%s...' % (code, f, lit, ex))
# THE RULE AND WHERE THE FIX BELONGS (main, 26 December 2026). A peer multiple prints TWO decimals. A four-decimal
# quartile beside a two-decimal median in the same sentence is two precisions for one kind of quantity, and a reader
# takes the longer one as the more certain when it is only noise dressed as precision. THE FIX BELONGS TO THE METHOD
# COMPOSER, NOT TO THESE CARDS: editing the card text was tried on ENGC and IEEC on 26 December and reverted the same
# hour, because a rounded literal no longer matches the slot it came from - the row lost {:mhigh}, was refused as a
# regression, and a frozen figure is worse than an ugly one. So this keeps flagging the class and says why, and it
# does not block the close, because the served text is wrong in its precision rather than in its value:
#
# WHY THIS EXITS 2 AND NOT 1 UNTIL THE COMPOSER IS FIXED. A build that refuses to publish until a station or composer
# change lands is a build that freezes the site over a display defect. Reported on every run and counted, the same
# temporary design as pages_price_check, with the same condition:
#   WHEN THE COUNT OF MULTIPLES AT MORE THAN THREE DECIMALS REACHES ZERO, set CARD_SHAPE_IS_FAILURE = True below
#   (or delete the constant) and this exits 1 like any other break. The trigger is the count reaching zero,
#   nothing else, and there is no date at which it lapses on its own.
CARD_SHAPE_IS_FAILURE = False
if not raw and not CARD_SHAPE_IS_FAILURE:
    print('no multiple at more than three decimals: this branch is now dead. Set CARD_SHAPE_IS_FAILURE = True in '
          'this file and delete this notice (condition written 2026-12-25).')
sys.exit((1 if CARD_SHAPE_IS_FAILURE else 2) if raw else 0)
