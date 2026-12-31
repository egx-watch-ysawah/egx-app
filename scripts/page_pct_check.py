"""Read-only check: a sentence that prints a price and derives percentages from it must have every percentage agree with that price.

The scenario sentences on a study page are authored text. No pipeline step renders them, so when the price in one moves and
the percentages do not, the page prints a live price beside frozen arithmetic and nothing notices. That is why this is a check
and not a fixer: it reports and never rewrites, and the repair is a re-render of the page.

Three things are read out of the sentence itself, and nothing else:
  - the direction word before each value (أعلى من / أقل من / فوق / تحت) decides the sign. The house prints the magnitude with
    either sign - NARE prints 31 after "أقل من", DTPP prints -7 after the same words - so the sign is not compared. The
    magnitude is.
  - the rounding is half-up on the magnitude.
  - an annotation inside the parentheses ("، وهي للمقارنة بس") is commentary, not part of the number.

It fails closed: inside a sentence that has this shape, a percentage that cannot be tied to a preceding parenthesised value
fails the check. A guard that passes what it cannot read is the same fault as a page that prints a plausible number where the
real one is missing.

    python3 scripts/page_pct_check.py .            # report; exit 1 on any disagreement
    python3 scripts/page_pct_check.py . --quiet    # totals only
"""
import glob
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

SAL = '\u0627\u0644\u0633\u0639\u0631'                        # السعر
PCT = '\u0628\u062d\u0648\u0627\u0644\u064a'                   # بحوالي
NUM = r'-?[\d][\d,]*\.?\d*'
PRICE = re.compile(SAL + r' (' + NUM + r')')
PAIR = re.compile(r'\((' + NUM + r')[^()]{0,40}?\)[^()]{0,60}?' + PCT + r' (' + NUM + r')%')
ANY = re.compile(PCT + r' (' + NUM + r')%')
# The same claim with the range printed in words instead of inside the parentheses: "نطاق القيمة A إلى B، والسعر P فوق
# النطاق بحوالي N%". Same arithmetic, different punctuation, and it went unseen by both the sync and the check until three
# pages were found printing 13 where the price gives 15. A parenthesised base between the range and the percentage means
# the percentage has its own base and is not this shape.
RANGE = re.compile(r'(' + NUM + r')\s*\u0625\u0644\u0649\s*(' + NUM + r')')


SINGLE_PAIR_READ = [0]   # sentences with exactly one pair, a range inside its bracket, and a price outside that range


def _num(s):
    return float(s.replace(',', ''))


def _rhu(x):
    return int(Decimal(repr(abs(x))).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def _strings(o, out):
    if isinstance(o, str):
        out.append(o)
    elif isinstance(o, list):
        for x in o:
            _strings(x, out)
    elif isinstance(o, dict):
        for x in o.values():
            _strings(x, out)


def check_page(path):
    """Every scenario sentence in one page that disagrees with its own price."""
    bad = []
    strs = []
    _strings(json.load(open(path, encoding='utf8')), strs)
    for s in strs:
        pm = PRICE.search(s)
        if not pm:
            continue
        pairs = list(PAIR.finditer(s))
        if len(pairs) < 2:          # the shape: one price, two or more derived percentages
            continue
        price = _num(pm.group(1))
        covered = [(m.start(), m.end()) for m in pairs]
        for m in ANY.finditer(s):
            if not any(a <= m.start() and m.end() <= b for a, b in covered):
                bad.append({'reason': 'unreadable', 'printed': m.group(1), 'expected': None,
                            'sentence': s[:200]})
        for m in pairs:
            v = _num(m.group(1))
            printed = _num(m.group(2))
            if v <= 0:
                bad.append({'reason': 'unreadable', 'printed': m.group(2), 'expected': None, 'sentence': s[:200]})
                continue
            exp = _rhu(100 * (price / v - 1))
            if _rhu(printed) != exp:
                bad.append({'reason': 'stale', 'value': v, 'printed': printed, 'expected': exp,
                            'price': price, 'sentence': s[:200]})
    for s in strs:
        pm = PRICE.search(s)
        if not pm:
            continue
        price = _num(pm.group(1))
        for rg in RANGE.finditer(s):
            m = ANY.search(s, rg.end())
            if not m:
                continue
            if ')' in s[rg.end():m.start()]:      # a parenthesised base sits between: this percentage is not the range's
                continue
            high = _num(rg.group(2))
            if high <= 0:
                bad.append({'reason': 'unreadable', 'printed': m.group(1), 'expected': None, 'sentence': s[:200]})
                continue
            exp = _rhu(100 * (price / high - 1))
            printed = _num(m.group(1))
            if _rhu(printed) != exp:
                bad.append({'reason': 'stale_words', 'value': high, 'printed': printed, 'expected': exp,
                            'price': price, 'sentence': s[:200]})
    # ONE PAIR, AND THE RANGE IS INSIDE ITS OWN BRACKET (main, 30 December 2026). The pass above needs two or more pairs
    # in one sentence, so «السعر 97.02 جنيه فوق نطاق القيمة كله (39.8 إلى 62.8) بحوالي 55%» was never read. Across the
    # pages the ready list carried when this was written there are 35 parenthesised price-over-base percentages: 30 sit
    # in sentences with two or more pairs, 5 sit in
    # sentences with exactly one. The base is the end the sentence points at - high when the price is above the range,
    # low when it is below - and it is only taken when the range sits INSIDE the bracket the percentage follows, so a
    # sentence whose «بحوالي 60%» is a price-to-book figure beside an unrelated bracket is not read as a range distance.
    # A sentence whose price is inside its range is left alone: its percentage is not about a range end.
    seen = set(x['sentence'] for x in bad)
    for s in strs:
        pm = PRICE.search(s)
        if not pm:
            continue
        pairs = list(PAIR.finditer(s))
        if len(pairs) != 1:
            continue
        m = pairs[0]
        inner = s[m.start():m.end()]
        rg = RANGE.search(inner)
        if not rg:
            continue
        price = _num(pm.group(1))
        lo, hi = _num(rg.group(1)), _num(rg.group(2))
        printed = _num(m.group(2))
        if price > hi:
            base, side = hi, 1
        elif price < lo:
            base, side = lo, -1
        else:
            continue
        if base <= 0:
            bad.append({'reason': 'unreadable', 'printed': m.group(2), 'expected': None, 'sentence': s[:200]})
            continue
        if s[:200] in seen:      # already reported by the range-in-words pass: one sentence is one finding
            continue
        SINGLE_PAIR_READ[0] += 1
        exp = _rhu(100 * (price / base - 1)) if side == 1 else _rhu(100 * (1 - price / base))
        if _rhu(printed) != exp:
            bad.append({'reason': 'stale_single_pair', 'value': base, 'printed': printed, 'expected': exp,
                        'price': price, 'sentence': s[:200]})
    return bad


def main(root, quiet=False):
    pages = sorted(glob.glob(f'{root}/studies_rest/studies_rest/pages/*.json'))
    flagged, total = [], 0
    for p in pages:
        bad = check_page(p)
        if bad:
            code = p.split('/')[-1][:-5]
            flagged.append((code, bad))
            total += len(bad)
    for code, bad in flagged:
        for b in bad:
            if b['reason'] == 'unreadable':
                print(f"FAIL {code}: a percentage that no preceding value accounts for: {b['printed']}% | {b['sentence']}")
            elif b['reason'] == 'stale_words':
                print(f"FAIL {code}: range top {b['value']:g} printed {b['printed']:g}% at a price of {b['price']:g}, which gives {b['expected']}% (range in words) | {b['sentence']}")
            else:
                print(f"FAIL {code}: {b['value']} printed {b['printed']:g}% at a price of {b['price']:g}, which gives {b['expected']}%")
    print(f"page percentages: {len(pages)} pages, {len(flagged)} flagged, {total} disagreeing figure(s)")
    return 1 if flagged else 0


if __name__ == '__main__':
    root = sys.argv[1] if len(sys.argv) > 1 else '.'
    sys.exit(main(root, '--quiet' in sys.argv))
