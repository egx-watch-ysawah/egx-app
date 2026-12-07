#!/usr/bin/env python3
"""A card must not print a close date that does not match the store row behind it.

The close build stops on its first failure and commits nothing, so a failed close leaves yesterday's
close serving under today's date. This checks the two things a reader can be misled by: a date printed
next to a price, and a price printed with no date at all. It reads the card text the renderer reads
(pages/<CODE>.json for a study card, pb/<CODE>.json for a range card) and the store row for the code.

It annotates and never blocks: the exit code is 0 unless --strict is passed, because the standing rule is
that a guard does not block or alter data. A card that states no price at all is reported separately: it
cannot be checked, and saying so is better than passing it.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MONTHS = 'يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر'.split()

# a price the card states: "السعر 47.60", "سعر السهم 4.10", "السعر الحالي 21.90"
# "سعر السهم 1 ديسمبر 2026" is a date, not a price: a number followed by a month name is excluded.
_MONTH = '(?:يناير|فبراير|مارس|أبريل|ابريل|مايو|يونيو|يوليو|أغسطس|اغسطس|سبتمبر|أكتوبر|اكتوبر|نوفمبر|ديسمبر)'
_NUM = r'(\d[\d,]*\.?\d*)'
PRICE = re.compile(
    r'(?:سعر السهم\s*' + _NUM + r'(?!\s*' + _MONTH + r')'
    r'|السعر\s*(?:الحالي\s*)?' + _NUM + r'\s*جنيه)')
# a date the card states: "إغلاق 26 نوفمبر 2026", "آخر إقفال متاح في 2 ديسمبر 2026", "إقفال 03/12/2026"
DATE_AR = re.compile(r'(?:إغلاق|إقفال)[^\d]{0,12}(\d{1,2})\s+(' + '|'.join(MONTHS) + r')\s+(\d{4})')
DATE_NUM = re.compile(r'(?:إغلاق|إقفال)[^\d]{0,12}(\d{1,2})/(\d{1,2})/(\d{4})')


def card_text(root, code):
    for sub in ('pages', 'pb'):
        p = os.path.join(root, 'studies_rest', 'studies_rest', sub, code + '.json')
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f:
                return json.load(f), sub
    return None, None


def body(obj, code):
    """The text of one code's card, wherever the file keeps it."""
    if isinstance(obj, dict) and isinstance(obj.get('stocks'), dict) and code in obj['stocks']:
        obj = obj['stocks'][code]
    return json.dumps(obj, ensure_ascii=False)


def dates_in(text):
    out = []
    for m in DATE_AR.finditer(text):
        out.append('%04d-%02d-%02d' % (int(m.group(3)), MONTHS.index(m.group(2)) + 1, int(m.group(1))))
    for m in DATE_NUM.finditer(text):
        out.append('%04d-%02d-%02d' % (int(m.group(3)), int(m.group(2)), int(m.group(1))))
    return out


def prices_in(text):
    out = []
    for a, b in PRICE.findall(text):
        v = a or b
        if v:
            out.append(float(v.replace(',', '')))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    strict = '--strict' in sys.argv
    root = args[0] if args else ROOT
    with open(os.path.join(root, 'store', 'index.json'), encoding='utf-8') as f:
        store = (json.load(f) or {}).get('rows') or {}
    bad, noprice, checked = [], [], 0
    for code, row in sorted(store.items()):
        obj, sub = card_text(root, code)
        if obj is None:
            continue
        text = body(obj, code)
        pr, dt = prices_in(text), dates_in(text)
        close, sdate = row.get('close'), row.get('date')
        if not pr:
            noprice.append((code, sub))
            continue
        checked += 1
        wrong_price = [x for x in pr if isinstance(close, (int, float)) and abs(x - close) > 0.005]
        wrong_date = [d for d in dt if d != sdate]
        if wrong_price or wrong_date:
            bad.append((code, sub, sorted(set(wrong_price))[:3], sorted(set(wrong_date))[:3], close, sdate))
    print('cards stating a price: %d | no price stated: %d | mismatched: %d' % (checked, len(noprice), len(bad)))
    for code, sub, wp, wd, close, sdate in bad:
        print('  %-6s %-6s price %s vs store %s | date %s vs store %s' % (code, sub, wp, close, wd, sdate))
    if noprice:
        print('no price stated (not checkable):', ' '.join(c for c, _ in noprice[:40]))
    # annotates, never blocks: the standing rule is that no guard blocks or alters data. --strict is for a
    # human running it by hand, not for a build step.
    return (1 if bad else 0) if strict else 0


if __name__ == '__main__':
    sys.exit(main())
