#!/usr/bin/env python3
"""page_yield_rule.py ROOT [--check] [-v]

A dividend yield printed on a study page is computed at build time from the per-share amount the page prints and the
card's own close, and the price the sentence names is the card's.

WHY A RULE AND NOT THREE EDITS (main, 30 December 2026): ISMQ printed «حوالي 5.2% من سعر 6.72» against a card at 6.55 -
6.72 was the 9 December close - CIRA printed «حوالي 1.4% على سعر 37.25» against 37.7, and MBSC printed «حوالي 6.2% من
القيمة السوقية على سعر 330» against 316.98, where 20.34 / 316.98 is 6.4%. Moving the price and leaving the percentage
would be worse than the fault: it would name the card's own price and contradict it in the next clause. So both are
derived here, from the two numbers the sentence itself prints, and nothing is stored that can go stale.

THE BASE IS THE PER-SHARE AMOUNT THE PAGE PRINTS, read in two places and nowhere else:
  - inside the sentence, in parentheses: «(0.5353 جنيه للسهم، حوالي 1.4% على سعر 37.25)» - CIRA and MBSC;
  - in the item's own value line, when the item is a distribution: «0.35 جنيه للسهم · آخر يوم مع الحق 16 نوفمبر 2026»
    - ISMQ. The item is the unit here for the same reason it is for the book multiple: the sentence prints the yield,
    the item prints the dividend.
A sentence that prints a percentage and no per-share amount anywhere in its item is reported as underivable and left
alone. This rule never guesses a dividend.

    python3 scripts/page_yield_rule.py .            # rewrite
    python3 scripts/page_yield_rule.py . --check    # report only
    python3 scripts/page_yield_rule.py . -v         # name every sentence
"""
import glob
import json
import os
import re
import sys
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pages_price_check import num, card_price_date
from price_only_sync import dump_like

# «حوالي 5.2% من سعر 6.72» / «حوالي 1.4% على سعر 37.25» / «حوالي 6.2% من القيمة السوقية على سعر 330»
YIELD = re.compile(r'(\u062d\u0648\u0627\u0644\u064a\s+)([\d]+(?:[.,]\d+)?)(\s*%\s*(?:\u0645\u0646\s+\u0627\u0644\u0642\u064a\u0645\u0629\s+'
                   r'\u0627\u0644\u0633\u0648\u0642\u064a\u0629\s*)?(?:\u0639\u0644\u0649|\u0645\u0646)\s+\u0633\u0639\u0631\s+)'
                   r'([\d][\d.,]*)')
PER_SHARE = re.compile(r'\(\s*([\d][\d.,]*)\s+\u062c\u0646\u064a\u0647\s+\u0644\u0644\u0633\u0647\u0645')      # (0.5353 جنيه للسهم
LEADING_PER_SHARE = re.compile(r'^\s*([\d][\d.,]*)\s+\u062c\u0646\u064a\u0647\s+\u0644\u0644\u0633\u0647\u0645')  # 0.35 جنيه للسهم
DIST_LABEL = '\u062a\u0648\u0632\u064a\u0639'                                                              # توزيع


def _rhu(x, dec):
    q = Decimal(1).scaleb(-dec)
    return Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP)


def _fmt_price(p):
    s = ('%g' % p)
    return s


def item_dividend(item):
    """the per-share amount an item prints for a distribution, or None"""
    if DIST_LABEL not in str(item.get('label') or ''):
        return None
    m = LEADING_PER_SHARE.match(str(item.get('value') or ''))
    return num(m.group(1)) if m else None


def rewrite_text(text, price, item_div):
    """(new_text, changes, underivable)"""
    changes, cannot = [], []

    def one(m):
        printed_pct = num(m.group(2))
        printed_price = num(m.group(4))
        base = None
        pm = PER_SHARE.search(text)
        if pm and num(pm.group(1)):
            base = num(pm.group(1))
        elif item_div:
            base = item_div
        if not base:
            cannot.append((m.group(0)[:80], printed_pct, printed_price))
            return m.group(0)
        dec = len(m.group(2).split('.')[1]) if '.' in m.group(2) else 0
        want_pct = float(_rhu(base / price * 100.0, dec))
        want_price = _fmt_price(price)
        lit_pct = ('%.' + str(dec) + 'f') % want_pct
        if printed_pct == want_pct and abs(printed_price - price) < 1e-9:
            return m.group(0)
        changes.append((m.group(0)[:80], printed_pct, lit_pct, printed_price, want_price))
        return m.group(1) + lit_pct + m.group(3) + want_price

    new = YIELD.sub(one, text)
    return new, changes, cannot


def walk(o, price, item_div, path, changed, cannot):
    if isinstance(o, dict):
        is_item = isinstance(o.get('label'), str) and ('effect' in o or 'tap_ar' in o)
        div = item_dividend(o) if is_item else None
        return {k: walk(v, price, div or item_div, path + '.' + k, changed, cannot) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, price, item_div, path + '[%d]' % i, changed, cannot) for i, v in enumerate(o)]
    if isinstance(o, str) and '%' in o:
        new, ch, cn = rewrite_text(o, price, item_div)
        for c in ch:
            changed.append((path, c))
        for c in cn:
            cannot.append((path, c))
        return new
    return o


def main():
    root = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else '.'
    CHECK = '--check' in sys.argv
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    pages, sentences, cannot_pages, details, cannot = 0, 0, [], {}, {}
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(p)[:-5]
        card = cards.get(code)
        price = num(card.get('price')) if card else None
        if not price:
            continue
        d = json.load(open(p))
        changed, could_not = [], []
        new = walk(d, price, None, '', changed, could_not)
        if changed:
            pages += 1
            sentences += len(changed)
            details[code] = changed
            if not CHECK:
                raw = open(p, 'rb').read()
                open(p, 'wb').write(dump_like(new, raw, raw))
        if could_not:
            cannot_pages.append(code)
            cannot[code] = could_not
    print(json.dumps({'pages_changed': pages, 'sentences_changed': sentences,
                      'pages_with_underivable_yield': len(cannot_pages)}, ensure_ascii=False))
    if '-v' in sys.argv or not CHECK:
        for c, v in details.items():
            for path, (old, pct, new_pct, old_p, new_p) in v:
                print('FIX %-5s %-34s %s%% at %s -> %s%% at %s' % (c, path.replace('.stocks.' + c, ''), pct, old_p, new_pct, new_p))
        for c, v in cannot.items():
            for path, (text, pct, price) in v:
                print('CANNOT %-5s %-30s %s%% at %s | %s' % (c, path.replace('.stocks.' + c, ''), pct, price, text))
    return 0


if __name__ == '__main__':
    sys.exit(main())
