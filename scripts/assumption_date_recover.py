"""Put back the day a study priced its market assumption, when a build walked that date forward.

A page's market_assumption block quotes the market price the study was priced at, and its as_of_ar names
the close that price belongs to. pages_price_sync used to rewrite every close date in a page to the card's
close, including that block's, while the block's value stayed: nine pages ended up saying "close of today"
over a number that was the close of days earlier. The sync no longer touches a labelled block's as_of_ar;
this pass puts each date back on a day the number really was the close, read from the stock's own bars.

    python3 scripts/assumption_date_recover.py . --check   # report only, writes nothing
    python3 scripts/assumption_date_recover.py .           # rewrite

A block is left alone when its value is the card's price (the sync owns that one), when no bar closed at its
value, or when its date already names a bar that closed at its value. When more than one bar closed at the
value, the newest one on or before the date the page currently names wins and the page is printed, so a
human can overrule. Run it once; a second run changes nothing.
"""
import glob
import json
import os
import re
import sys

from price_only_sync import dump_like

CLOSE_WORDS = ('\u0625\u063a\u0644\u0627\u0642', '\u0625\u0642\u0641\u0627\u0644')   # إغلاق, إقفال
MONTHS = {
    '\u064a\u0646\u0627\u064a\u0631': 1, '\u0641\u0628\u0631\u0627\u064a\u0631': 2, '\u0645\u0627\u0631\u0633': 3,
    '\u0623\u0628\u0631\u064a\u0644': 4, '\u0627\u0628\u0631\u064a\u0644': 4, '\u0645\u0627\u064a\u0648': 5,
    '\u064a\u0648\u0646\u064a\u0648': 6, '\u064a\u0648\u0644\u064a\u0648': 7, '\u0623\u063a\u0633\u0637\u0633': 8,
    '\u0627\u063a\u0633\u0637\u0633': 8, '\u0633\u0628\u062a\u0645\u0628\u0631': 9, '\u0623\u0643\u062a\u0648\u0628\u0631': 10,
    '\u0627\u0643\u062a\u0648\u0628\u0631': 10, '\u0646\u0648\u0641\u0645\u0628\u0631': 11, '\u062f\u064a\u0633\u0645\u0628\u0631': 12,
}


def bars(root, code):
    p = os.path.join(root, 'store/%s.json' % code)
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    return [r for r in (d.get('bars') or []) if len(r) > 4]


def main(root, check=False, verbose=False):
    cards = {}
    for p in glob.glob(os.path.join(root, 'studies_rest/studies_rest/pb/*.json')):
        d = json.load(open(p))
        cards[d.get('code') or os.path.basename(p)[:-5]] = d
    rows, written = [], 0
    for p in sorted(glob.glob(os.path.join(root, 'studies_rest/studies_rest/pages/*.json'))):
        code = os.path.basename(p)[:-5]
        card = cards.get(code) or {}
        price = card.get('price')
        raw = open(p, 'rb').read()
        page = json.loads(raw.decode('utf8'))
        stock = (page.get('stocks') or {}).get(code)
        if not isinstance(stock, dict) or not isinstance(price, (int, float)):
            continue
        bs = bars(root, code)
        touched = False
        for key, blk in list(stock.items()):
            if not isinstance(blk, dict) or 'label_ar' not in blk or not isinstance(blk.get('value'), (int, float)):
                continue
            aso = str(blk.get('as_of_ar') or '')
            if not any(w in aso for w in CLOSE_WORDS):
                continue
            m = re.search(r'(\d{1,2})\s+(\S+)\s+(\d{4})', aso)
            mon = MONTHS.get(m.group(2).strip('\u060c).')) if m else None
            if not (m and mon):
                continue
            cur = '%04d-%02d-%02d' % (int(m.group(3)), mon, int(m.group(1)))
            val = float(blk['value'])
            if abs(val - float(price)) <= 0.5 * 10 ** -2 + 1e-9:
                continue          # the block is the card's own price; the sync keeps its date right
            if not bs:
                rows.append((code, key, cur, '-', '-', 'no store bars'))
                continue
            cands = sorted(r[0] for r in bs if abs(float(r[4]) - val) <= 0.5 * 10 ** -2 + 1e-9)
            if not cands:
                rows.append((code, key, cur, '-', '-', 'no bar closes at %.4g' % val))
                continue
            if cur in cands:
                continue          # the date already names a day this number was the close
            pool = [c for c in cands if c <= cur]
            new = pool[-1] if pool else cands[0]
            note = 'only match' if len(cands) == 1 else 'newest of %d matches on or before %s' % (len(cands), cur)
            if len(cands) > 1:
                note += ' [%s]' % ', '.join(cands)
            blk['as_of_ar'] = aso[:m.start()] + '%d %s %d' % (
                int(new[8:10]), [k for k, v in MONTHS.items() if v == int(new[5:7])][0], int(new[:4])) + aso[m.end():]
            rows.append((code, key, cur, new, '%.4g' % val, note))
            touched = True
        if touched:
            written += 1
            if not check:
                open(p, 'wb').write(dump_like(page, raw, json.loads(raw.decode('utf8'))))
    for r in rows:
        print('%-6s %-22s %s -> %s  value %s  %s' % r)
    print('%d blocks dated back, %d pages %s' % (len(rows), written, 'reported (nothing written)' if check else 'written'))
    return 1 if (check and rows) else 0


if __name__ == '__main__':
    args = sys.argv[1:]
    root = next((a for a in args if not a.startswith('-')), '.')
    sys.exit(main(root, check='--check' in args, verbose='-v' in args))
