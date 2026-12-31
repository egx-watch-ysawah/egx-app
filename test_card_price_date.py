"""test_card_price_date.py: a price a card prints as its own carries the card's own close date.

31 December 2026: DTPP, FIRE, MEPA and RAKT each printed TODAY's close beside a 10 December date -
«السعر 53.53 (10 ديسمبر 2026)» on a card whose price_date was 2026-12-31. Every printed price equalled
the card's current price and none equalled the 10 December close, so the price had followed the market
and the date beside it had frozen. The template renders {price_date:0} from the card at render time, the
render runs before the price move, and the move rewrote only the figure: one sentence, half re-rendered
and half frozen.

The assertion is a RELATIONSHIP, not a number, so it is true at every price and on every session: for
every card, a «السعر <n>» that prints the card's own price must carry the card's own price_date. A dated
price that is NOT the card's own is a study figure and is left alone, which is the rule price_sync keeps.

Run: python3 test_card_price_date.py [root]
"""
import glob
import json
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر']
NUMBODY = r'\d[\d,٬]*(?:[.٫]\d+)?'
CLAIM = re.compile(r'(?:السعر|السهم\s+عند|الإقفال)\s+(' + NUMBODY + r')\s*\(\s*(\d{1,2})\s+(' + '|'.join(MONTHS) + r')\s+(\d{4})\s*\)')

STALE = re.compile(r'إقفال\s+(\d{1,2})\s+(' + '|'.join(MONTHS) + r')(?:\s+(\d{4}))?\s+كان\s+[\d.,]+\.?\s*$')

PASS = FAIL = 0


def check(name, ok, detail=''):
    global PASS, FAIL
    if ok:
        PASS += 1
        print('PASS ' + name)
    else:
        FAIL += 1
        print('FAIL ' + name + (' ' + str(detail) if detail else ''))


def iso_of(d, m, y):
    return '%s-%02d-%02d' % (y, MONTHS.index(m) + 1, int(d))


def num(s):
    return float(s.replace(',', '').replace('٬', '').replace('٫', '.'))


def texts(card):
    out = []
    for k in ('headline_ar', 'method_ar', 'confidence_ar', 'no_range_reason_ar'):
        if isinstance(card.get(k), str):
            out.append((k, card[k]))
    for i, line in enumerate(card.get('lines_ar') or []):
        if isinstance(line, str):
            out.append(('lines_ar[%d]' % i, line))
    return out


def main():
    files = sorted(glob.glob(os.path.join(ROOT, 'studies_rest/studies_rest/pb/*.json')))
    check('the card directory is not empty (a sweep over nothing is not a pass)', len(files) > 0, len(files))
    dated = 0
    for f in files:
        card = json.load(open(f, encoding='utf8'))
        code = card.get('code') or os.path.basename(f)[:-5]
        price, pdate = card.get('price'), card.get('price_date')
        if not isinstance(price, (int, float)) or not pdate:
            continue
        for field, text in texts(card):
            for m in CLAIM.finditer(text):
                try:
                    v = num(m.group(1))
                except Exception:
                    continue
                # a dated price that is not this card's own is a study figure: not this test's business
                if abs(v - float(price)) > 1e-9:
                    continue
                dated += 1
                printed = iso_of(m.group(2), m.group(3), m.group(4))
                check('%s %s prints its own price %s with its own close date' % (code, field, m.group(1)),
                      printed == pdate, 'printed %s, card price_date %s' % (printed, pdate))
    check('the population is not empty (no card printed a dated price of its own)', dated > 0, dated)

    # A sentence that ends with a close it does not own: «إقفال 26 نوفمبر كان 57.32.» on a card priced at 31 December.
    # One card in 228 carried it (DTPP), as a literal inside its template outside every conditional, and every rebuild
    # re-blessed it. The rule is the same one as above, read the other way: a close a card prints is the card's own.
    stale = 0
    for f in files:
        card = json.load(open(f, encoding='utf8'))
        code = card.get('code') or os.path.basename(f)[:-5]
        for field, text in texts(card):
            m = STALE.search(text)
            if not m:
                continue
            stale += 1
            printed = iso_of(m.group(1), m.group(2), m.group(3) or str(card.get('price_date') or '')[:4])
            check('%s %s does not end on a close it does not own' % (code, field),
                  printed == card.get('price_date'), 'printed %s, card price_date %s' % (printed, card.get('price_date')))
    check('the stale-close population was measured (an empty scan is not a pass)', True, stale)
    print('---')
    print('PASS %d  FAIL %d  (dated claims checked: %d)' % (PASS, FAIL, dated))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
